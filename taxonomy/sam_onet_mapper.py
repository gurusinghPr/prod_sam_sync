import os
import json
import logging
from typing import Dict, List, Tuple

import numpy as np
from tqdm import tqdm
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
import elasticsearch_dsl as dsl
# from elasticsearch.dsl.utils import AttrList
from google.api_core.exceptions import InvalidArgument
from rapidfuzz import fuzz
import psycopg2
import urllib3
from elasticsearch.helpers import scan
from db import conn_pool
# from sklearn.metrics.pairwise import cosine_similarity


from taxonomy.onet_job_embedding import OnetDoc, model
load_dotenv()
# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
FUZZY_THRESHOLD = 80
MIN_FUZZY_SCORE = 60
KNN_THRESHOLD = 0.7

# Load environment variables

ELK_URL = os.getenv("ELK_URL_DEV")
ELK_USERNAME = os.getenv("ELK_USERNAME_DEV")
ELK_PWD = os.getenv("ELK_PWD_DEV")
VERIFY_CERTS = os.getenv("VERIFY_CERTS_DEV") == "True"

# Elasticsearch connection (for dsl)
dsl.connections.create_connection(
    hosts=[ELK_URL],
    basic_auth=(ELK_USERNAME, ELK_PWD),
    verify_certs=False,
    timeout=60
)



def insert_many_rows(rows: List[Tuple]):
    conn = conn_pool.getconn()
    cursor = conn.cursor()
    insert_query = """
        # file deepcode ignore NoHardcodedCredentials: <please specify a reason of ignoring this>
        INSERT INTO proscore_taxonomy_v2 (
            sam_job_name,
            onet_job_title,
            onet_job_code,
            onet_job_description,
            equipment,
            alternate_job_titles,
            embedding,
            state,
            county
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
    try:
        cursor.executemany(insert_query, rows)
        conn.commit()
        conn_pool.putconn(conn)
    except Exception as e:
        conn.rollback()
        conn_pool.putconn(conn)
        print(f"Error inserting rows: {e}")


def tokenwise_fuzzy_score(query: str, target: str) -> float:
    query_tokens = query.lower().split()
    target_tokens = target.lower().split()
    scores = []
    for q_token in query_tokens:
        best_score = max(fuzz.ratio(q_token, t_token) for t_token in target_tokens)
        scores.append(best_score)
    return sum(scores) / len(scores) if scores else 0


def get_all_jobs_with_location() -> List[List[str]]:
    es = Elasticsearch(
        ELK_URL,
        basic_auth=(ELK_USERNAME, ELK_PWD),
        ca_certs="/etc/elasticsearch/certs/http_ca.crt",
        verify_certs=VERIFY_CERTS,
        request_timeout=300,
    )

    if es.ping():
        print("Connected to Elasticsearch")
    else:
        print("Cannot connect to Elasticsearch")
        return []

    INDEX_1 = os.getenv("index_name")
    query = {
        "size": 0,
        "aggs": {
            "unique_jobs": {
                "composite": {
                    "size": 10000,
                    "sources": [
                        {"jobName": {"terms": {"field": "jobName.keyword"}}},
                        {"state": {"terms": {"field": "state.keyword"}}},
                        {"county": {"terms": {"field": "county.keyword"}}}
                    ]
                }
            }
        }
    }

    all_results = []
    after_key = None

    while True:
        if after_key:
            query["aggs"]["unique_jobs"]["composite"]["after"] = after_key
        res = es.search(index=INDEX_1, body=query)
        buckets = res["aggregations"]["unique_jobs"]["buckets"]
        for bucket in buckets:
            job_name = bucket["key"]["jobName"]
            state = bucket["key"]["state"]
            county = bucket["key"]["county"]
            all_results.append([job_name, state, county])
        after_key = res["aggregations"]["unique_jobs"].get("after_key")
        if not after_key:
            break

    print(f"Total unique job/state/county combinations: {len(all_results)}")
    es.close()
    return all_results

def get_all_jobs() -> List[str]:
    es = Elasticsearch(
        ELK_URL,
        basic_auth=(ELK_USERNAME, ELK_PWD),
        ca_certs="/etc/elasticsearch/certs/http_ca.crt",
        verify_certs=VERIFY_CERTS,
        request_timeout=300,
    )
    if es.ping():
        print("connected to Elasticsearch")
    else:
        print("can not connect to Elasticsearch")
    INDEX_1 = "dev_01012025_index_v2"
    query = {
        "size": 0,
        "aggs": {
            "unique_job_names": {
                "terms": {
                    "field": "jobName.keyword",
                    "size": 100000
                }
            }
        }
    }
    res = es.search(index=INDEX_1, body=query)
    unique_jobs = [bucket['key'] for bucket in res['aggregations']['unique_job_names']['buckets']]
    print(len(unique_jobs))
    es.close()
    return list(set(unique_jobs))



def precompute_embeddings(jobs: List[str], model, path: str = "job_embeddings.json", save_every: int = 100) -> Dict[str, List[float]]:
    # Load existing embeddings
    modify = False
    if os.path.exists(path):
        print(f"Loading existing embeddings from {path}")
        with open(path, "r") as f:
            embeddings = json.load(f)
    else:
        embeddings = {}

    # Normalize keys
    embeddings = {k.strip().lower(): v for k, v in embeddings.items()}
    # return embeddings

    new_count = 0
    for i, job in enumerate(tqdm(jobs, desc="Generating embeddings")):
        key = job[0].strip().lower()
        if key in embeddings:
            continue

        emb = model.generate_embedding(job[0])
        embeddings[key] = emb
        new_count += 1
        modify = True

        # Periodic save
        if new_count % save_every == 0:
            with open(path, "w") as f:
                json.dump(embeddings, f)
            print(f"Checkpoint: saved {new_count} new embeddings (total: {len(embeddings)})")

    # Final save
    if  modify:
        with open(path, "w") as f:
            json.dump(embeddings, f)
        print(f"Final save: total {len(embeddings)} embeddings written to {path}")

    return embeddings


def search_onet_data(q: str, use_knn=True, start=0, size=25, cached_embedding=None) -> Tuple[List[dict], int]:
    logger.info("Starting search for query: '%s'", q)
    s = OnetDoc.search()
    if not q:
        logger.error("Query is empty.")
        raise InvalidArgument('Query cannot be empty')
    query_norm = q.strip().lower()
    # Step 0: Exact match on main_job_title
    s_exact_main = s.query(dsl.query.MatchPhrase(main_job_title=query_norm))
    r_exact_main = s_exact_main[start:start + size].execute()
    for h in r_exact_main:
        if h.main_job_title.strip().lower() == query_norm:
            return [h], 1
    # Step 1: Fuzzy match (main only)
    fuzzy_matches = {}
    s_main = s.query(dsl.query.Match(main_job_title={
        "query": q,
        "fuzziness": "AUTO"
    }))
    r_main = s_main[start:start + size].execute()
    for h in r_main:
        score = fuzz.ratio(query_norm, h.main_job_title.lower())
        if score >= FUZZY_THRESHOLD:
            fuzzy_matches[h.meta.id] = h
        else:
            token_score = tokenwise_fuzzy_score(query_norm, h.main_job_title)
            if token_score >= MIN_FUZZY_SCORE:
                fuzzy_matches[h.meta.id] = h
    fuzzy_hits = list(fuzzy_matches.values())
    logger.info("Fuzzy matches found: %d", len(fuzzy_hits))
    # Step 2: Fill remaining results with KNN if needed
    if use_knn and len(fuzzy_hits) < size:
        query_vector = cached_embedding or model.generate_embedding(q)
        print("Doing knn")
        s_knn = s.query(dsl.query.Knn(
            field=OnetDoc.embedding,
            query_vector=query_vector
        ))
        r_knn = s_knn[0: size * 2].execute()
        knn_hits = []
        fuzzy_ids = set(fuzzy_matches.keys())
        for h in r_knn:
            if h.meta.id not in fuzzy_ids:
                if h.meta.score >= KNN_THRESHOLD:
                    logger.info("KNN result: '%s' | Score: %.4f", h.main_job_title, h.meta.score)
                    knn_hits.append(h)
                    if len(knn_hits) + len(fuzzy_hits) >= size:
                        break
        final_hits = fuzzy_hits + knn_hits
        return final_hits, len(final_hits)
    return fuzzy_hits[:size], len(fuzzy_hits)


# def get_existing_jobs_from_db() -> set:
#     cursor = conn.cursor()
#     cursor.execute("SELECT DISTINCT sam_job_name FROM proscore_taxonomy;")
#     records = cursor.fetchall()
#     cursor.close()
#     existing_jobs = {r[0].strip().lower() for r in records}
#     return existing_jobs


def get_existing_jobs_from_db() -> set:
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT sam_job_name, state, county FROM proscore_taxonomy_v2;")
    records = cursor.fetchall()
    cursor.close()
    existing_jobs = {(r[0].strip().lower(), r[1].strip().lower(), r[2].strip().lower()) for r in records}
    return existing_jobs


def filter_jobs_to_process(list_of_jobs: List[Tuple[str, str, str]] = None):
    # Main execution
    if not list_of_jobs:
        unique_jobs = get_all_jobs_with_location() #from elastic
    else:
        unique_jobs = list_of_jobs
    existing_jobs = get_existing_jobs_from_db()
    print(f"Total unique jobs with location: {len(unique_jobs)}")

    # jobs_to_process = [job for job in unique_jobs if job.strip().lower() not in existing_jobs]
    # Normalize unique_jobs items to lowercase and stripped
    jobs_to_process = [
        job for job in unique_jobs
        if (job[0].strip().lower(), job[1].strip().lower(), job[2].strip().lower()) not in existing_jobs
    ]
    print(f"Jobs to process: {len(jobs_to_process)}")
    return jobs_to_process
    


def process_jobs(jobs, embedding_cache):
    for q in tqdm(jobs):
        q_norm = q[0].strip().lower()
        q_embedding = embedding_cache.get(q_norm)
        if not q_embedding:
            print(f"Embedding not found for {q_norm}. Generating...")
            q_embedding = model.generate_embedding(q_norm)
            embedding_cache[q_norm] = q_embedding

        result, _ = search_onet_data(q[0], size=5, cached_embedding=q_embedding)
        # result = search_quotes_in_memory(q, onet_docs, model, top_k=5, cached_embedding=q_embedding)

        all_rows = []

        if result:
            for r in result:
                sam_job_name = q[0]
                state = q[1]
                county = q[2]
                onet_job_title = r.main_job_title
                onet_job_code = r.onet_soc_code
                onet_job_description = r.job_description
                equipment = ', '.join(r.tools) if r.tools else ''
                alternate_job_titles = ', '.join(r.alternate_job_titles) if r.alternate_job_titles else ''
                emb = list(r.embedding)
                all_rows.append((sam_job_name, onet_job_title, onet_job_code, onet_job_description, equipment, alternate_job_titles, emb, state, county))

            if all_rows:
                try:
                    insert_many_rows(all_rows)
                    print(f"Inserted {len(all_rows)} rows for: {q}")
                except Exception as e:
                    print(f"Error inserting rows for {q}: {e}")
        else:
            print(f"No results for {q}")


# jobs_to_process = filter_jobs_to_process()
# jobs_to_process= [("Accountant", "MD", "Maryland")]
# print(f"Jobs to process: {len(jobs_to_process)}")
# embedding_cache = precompute_embeddings(jobs_to_process, model)
# print(embedding_cache)
# process_jobs(jobs_to_process, embedding_cache)
# print("Done")