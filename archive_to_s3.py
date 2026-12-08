import os
from datetime import datetime, timezone
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

database_url = os.getenv("DATABASE_URL")
bucket = os.getenv("S3_BUCKET_NAME")
region = os.getenv("AWS_DEFAULT_REGION", "ap-southeast-1")
if not database_url or not bucket:
    raise ValueError("DATABASE_URL and S3_BUCKET_NAME must be set in .env")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

engine = create_engine(database_url)
df = pd.read_sql("SELECT * FROM public.raw_weather_hourly", engine)

now = datetime.now(timezone.utc)
local_file = "raw_weather_snapshot.parquet"
s3_key = f"raw/weather/dt={now:%Y-%m-%d}/run_{now:%H%M%SZ}.parquet"
df.to_parquet(local_file, index=False)

s3 = boto3.client(
    "s3",
    region_name=region,
    config=Config(s3={"addressing_style": "path"}),
)
try:
    s3.head_bucket(Bucket=bucket)
except ClientError:
    if region == "us-east-1" or os.getenv("AWS_ENDPOINT_URL"):
        s3.create_bucket(Bucket=bucket)
    else:
        s3.create_bucket(
            Bucket=bucket,
            CreateBucketConfiguration={"LocationConstraint": region},
        )

s3.upload_file(local_file, bucket, s3_key)
os.remove(local_file)

objs = s3.list_objects_v2(Bucket=bucket, Prefix="raw/weather/").get("Contents", [])
print(f"SUCCESS! Archived {len(df)} rows to s3://{bucket}/{s3_key} ({len(objs)} file(s) in prefix)")
