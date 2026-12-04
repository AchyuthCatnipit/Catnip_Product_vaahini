"""Checks the Bedrock API key: lists usable models, then sends a test prompt."""
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

region = os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION")
if not os.getenv("AWS_BEARER_TOKEN_BEDROCK") or not region:
    raise SystemExit("Set AWS_BEARER_TOKEN_BEDROCK and BEDROCK_REGION in .env")
print(f"Region: {region}")

bedrock = boto3.client("bedrock", region_name=region)

print("\nInference profiles (use these IDs for most newer models):")
try:
    for p in bedrock.list_inference_profiles()["inferenceProfileSummaries"]:
        print(f"  {p['inferenceProfileId']}")
except Exception as e:
    print(f"  could not list: {e}")

print("\nOn-demand text models:")
try:
    for m in bedrock.list_foundation_models(byOutputModality="TEXT",
                                            byInferenceType="ON_DEMAND")["modelSummaries"]:
        print(f"  {m['modelId']}")
except Exception as e:
    print(f"  could not list: {e}")

model = os.getenv("BEDROCK_MODEL_ID")
if not model:
    print("\nNow set BEDROCK_MODEL_ID in .env to one of the IDs above and run again.")
else:
    runtime = boto3.client("bedrock-runtime", region_name=region)
    resp = runtime.converse(
        modelId=model,
        messages=[{"role": "user", "content": [{"text": "Reply with exactly: Bedrock OK"}]}],
        inferenceConfig={"maxTokens": 20},
    )
    print(f"\nModel {model} replied: {resp['output']['message']['content'][0]['text']}")
    print(f"Tokens used: {resp['usage']}")