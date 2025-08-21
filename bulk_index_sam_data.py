from dotenv import load_dotenv
load_dotenv()
import logging
import os
import time
import warnings
from pathlib import Path
from typing import Dict, List, Union
import json
import boto3
from sam_index_mapping import final_mappings
from pydantic import ValidationError
from elasticsearch import Elasticsearch, helpers
from psycopg2.extras import execute_values
from db import conn_pool

from taxonomy.onet_job_embedding import model
from taxonomy.sam_onet_mapper import filter_jobs_to_process, process_jobs, precompute_embeddings
import multiprocessing
lock = multiprocessing.Lock()

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)




def remove_empty_keys(
    data: Union[Dict, List, str, int, float],
) -> Union[Dict, List, str, int, float]:
    """
    if any key in the dictionary is empty, remove it from the dict
    """
    if isinstance(data, dict):
        clean_dict = {}
        for key, value in data.items():
            cleaned_value = remove_empty_keys(value)
            if cleaned_value or cleaned_value == 0:
                clean_dict[key] = cleaned_value

        # If all values in the dictionary are empty strings, remove the key
        if all(v == "" for v in clean_dict.values()):
            return {}
        return clean_dict

    elif isinstance(data, list):
        return [remove_empty_keys(item) for item in data if item or item == 0]

    return data


def process_json_file(file_path, indexName, es):
    jobs_data_taxonomy = []
    try:
        with open(file_path, "r") as f:
            d1 = json.load(f)
            logger.info(f"Successfully loaded file {file_path}")
            batch_size = 1000
            insert_values = []

            batch_of_documents = []
            for job in d1["allJobs"]:
                jobs_data_taxonomy.append((job["jobName"], job["state"], job["county"]))
                try:
                    job["minimumWage"] = float(job["minimumWage"])
                    job["Rate"] = float(job["Rate"])
                except ValidationError as e:
                    logger.warning("Validation error:", e, "This is the object: ", job)

                # Add indexing timestamp
                job["indexedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")

                job_doc = {
                    "_index": indexName,
                    "_id": job["id"],  # Use the 'id' from the job data
                    "_source": job
                }
                county = job.get("county", None)
                state = job.get("state", None)
                job_name = job.get("jobName", None)  # or job.get("jobs") if the key is "jobs"
                s3_path = job.get('s3Path', '')
                job_code = job.get('JobCode')

                parts = s3_path.split("/")
                year, month, day = parts[4], parts[5], parts[6]
                # year ="2025"
                # month = "1"
                # day = "1"
                sam_date = f"{year}-{month.zfill(2)}-{day.zfill(2)}"

                batch_of_documents.append(job_doc)
                insert_values.append((county, state, job_name, sam_date, s3_path, job_code))

                if len(batch_of_documents) >= batch_size:
                    helpers.bulk(es, batch_of_documents)
                    logger.info(
                        f"Successfully indexed {len(batch_of_documents)} jobs into Elasticsearch!!"
                    )
                    with lock:
                        conn = conn_pool.getconn()
                        try:
                            cursor = conn.cursor()
                            execute_values(
                                cursor,
                                """
                                INSERT INTO public.job_name_log (county, state, jobs, sam_date, s3_path, job_code)
                                VALUES %s
                                """,
                                insert_values
                            )
                            conn.commit()
                        finally:
                            insert_values.clear()
                            cursor.close()
                            conn_pool.putconn(conn)


            if len(batch_of_documents) > 0:
                helpers.bulk(es, batch_of_documents)
                logger.info(
                    f"Successfully indexed remaining {len(batch_of_documents)} jobs into Elasticsearch!!"
                )

                if insert_values:
                    with lock:
                        conn = conn_pool.getconn()
                        try:
                            cursor = conn.cursor()
                            execute_values(
                                cursor,
                                """
                                INSERT INTO public.job_name_log (county, state, jobs, sam_date, s3_path, job_code)
                                VALUES %s
                                """,
                                insert_values
                            )
                            conn.commit()
                        finally:
                            insert_values.clear()
                            cursor.close()
                            conn_pool.putconn(conn)
                    logger.info(f"Inserted remaining {len(insert_values)} rows")

    except json.JSONDecodeError as e:
        logger.error(f"Error decoding JSON from file {file_path}: {e}")
    except Exception as e:
        logger.error(f"Error processing file {file_path}: {e}")
        raise e
    return jobs_data_taxonomy


def traverse_and_process_json_files(root_directory: str, indexName, es):
    root_path = Path(root_directory)
    jobs_data_taxonomy = []

    for file_path in sorted(root_path.rglob("*.json")):
        logger.info(f"Processing file {file_path}")
        jobs_data_taxonomy.extend(process_json_file(str(file_path), indexName, es))
    return jobs_data_taxonomy

def get_all_files_from_s3(bucket_name, prefix=''):
    s3 = boto3.session.Session(aws_access_key_id=app_config.AWS_ACCESS_KEY_ID, aws_secret_access_key=app_config.AWS_SECRET_ACCESS_KEY).client('s3')
    paginator = s3.get_paginator('list_objects_v2')
    operation_parameters = {'Bucket': bucket_name, 'Prefix': prefix}
    page_iterator = paginator.paginate(**operation_parameters)

    files = []
    for page in page_iterator:
        files.extend([content['Key'] for content in page.get('Contents', [])])
    return files

def run_indexing(data_folder_path):
    """Index data from the specified folder to Elasticsearch for all environments."""

    # if not data forlder exist return
    if not os.path.exists(data_folder_path):
        print(f"The provided data folder '{data_folder_path}' does not exist.")
        return

    warnings.filterwarnings("ignore")

    envs = ['prod']
    for env in envs:
        logger.info(f"Processing environment: {env}")
        
        # Get environment-specific configuration
        elk_url = os.getenv("ELK_URL")
        elk_username = os.getenv("ELK_USERNAME")
        elk_pwd = os.getenv("ELK_PWD")
        indexName = os.getenv("index_name")

        # Initialize Elasticsearch client
        try:
            es = Elasticsearch(
                elk_url,    
                basic_auth=(elk_username, elk_pwd),
                ca_certs="/etc/elasticsearch/certs/http_ca.crt",
                verify_certs=False,
                request_timeout=300,
            )
        except Exception as e:
            logger.error(f"Failed to initialize Elasticsearch client for {env}: {str(e)}")
            continue

        # Test connection
        try:
            if not es.ping():
                logger.error(f"Cannot connect to Elasticsearch for {env}")
                continue
            logger.info(f"Successfully connected to Elasticsearch for {env}")
        except Exception as e:
            logger.error(f"Error while testing Elasticsearch connection for {env}: {str(e)}")
            continue

        # Create index if it doesn't exist
        try:
            if not es.indices.exists(index=indexName):
                es.indices.create(index=indexName, mappings=final_mappings)
                logger.info(f"Created new index: {indexName}")
            else:
                logger.info(f"Using existing index: {indexName}")
        except Exception as e:
            logger.error(f"Error while creating/checking index {indexName}: {str(e)}")
            continue

        # Process files
        jobs_data_taxonomy = traverse_and_process_json_files(data_folder_path, indexName, es)
        
        #insert taxonomy data
        logger.info(f"Total jobs to process for taxonomy: {len(jobs_data_taxonomy)}")
        jobs_to_process = filter_jobs_to_process(jobs_data_taxonomy)
        logger.info(f"Total jobs to process for taxonomy after removing existing jobs: {len(jobs_to_process)}")
        embedding_cache = precompute_embeddings(jobs_to_process, model)
        try:
            process_jobs(jobs_to_process, embedding_cache)
        except Exception as e:
            logger.error(f"Error while processing jobs for taxonomy: {str(e)}")
        

if __name__ == "__main__":
    # path = r"C:\Users\Guru\Desktop\2025_1"
    # start_date = "2025-01-01"
    # pst_timezone = pytz.timezone('America/Los_Angeles')
    # today = datetime.now(pst_timezone)
    # # Convert start_date to a datetime object
    # current_date = datetime.strptime(start_date, '%Y-%m-%d').replace(tzinfo=pst_timezone)
    #
    # while current_date <= today:
    #     year = current_date.year
    #     month = current_date.month
    #     day = current_date.day
    #
    #     # Generate the prefix for the current date
    #     prefix = f"{month}\{day}"
    #     print(f"{path}\{prefix}")
    #
    #     run_indexing(f"{path}\{prefix}")
    #     current_date += timedelta(days=1)

    run_indexing(r'/Users/guruprasad/data')

