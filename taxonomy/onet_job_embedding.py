import asyncio
import csv
import json
from time import time
import os

import elasticsearch_dsl as dsl
from taxonomy.embedding import OpenAIEmbedding

model = OpenAIEmbedding()
dsl.connections.create_connection(hosts=[os.getenv("ELK_URL")], basic_auth=(os.getenv("ELK_USERNAME"), os.getenv("ELK_PWD")), verify_certs=os.getenv("VERIFY_CERTS"), timeout=60)

class OnetDoc(dsl.Document):
    main_job_title: str
    job_description: str
    alternate_job_titles: list[str]
    tools: list[str]
    onet_soc_code: str
    embedding: list[float] = dsl.mapped_field(dsl.DenseVector(), init=False)

    class Index:
        name = os.getenv("onet_data_index")

    def clean(self):
        if not self.embedding:
            text = f"{self.main_job_title}: {self.job_description} Alternate job titles: {', '.join(self.alternate_job_titles)}"
            self.embedding = model.generate_embedding(text)

def ingest_progress(count, start):
    elapsed = time() - start
    print(f'\rIngested {count} quotes. ({count / elapsed:.0f}/sec)', end='')


def ingest_onet_jobs_with_embedding():
    if OnetDoc._index.exists():
        OnetDoc._index.delete()
    OnetDoc.init()

    with open('taxonomy/onet_reduced_transformed_data.json') as f:
        data = json.load(f)
        count = 0
        start = time()
        for row in data:
            q = OnetDoc(main_job_title=row['main_job_title'], job_description=row['job_description'],
                        onet_soc_code=row['onet_soc_code'], alternate_job_titles=row['alternate_job_titles'], tools=row['tools_related_to_this_job_title'])
            q.save()
            count += 1
            if count % 10 == 0:
                ingest_progress(count, start)
        ingest_progress(count, start)



if __name__ == '__main__':
    ingest_onet_jobs_with_embedding()
