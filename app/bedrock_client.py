import json
from typing import Any, Dict

import boto3


def _build_nova_request(prompt: str) -> Dict[str, Any]:
    return {
        'messages': [
            {
                'role': 'user',
                'content': [
                    {
                        'text': prompt,
                    }
                ],
            }
        ],
        'inferenceConfig': {
            'max_new_tokens': 300,
            'temperature': 0.3,
            'top_p': 0.9,
        },
    }


def generate_bedrock_response(prompt: str, model_id: str, region: str) -> str:
    client = boto3.client('bedrock-runtime', region_name=region)

    body = json.dumps(_build_nova_request(prompt))
    response = client.invoke_model(
        modelId=model_id,
        body=body,
        contentType='application/json',
        accept='application/json',
    )
    payload = json.loads(response['body'].read())

    output = payload.get('output', {})
    message = output.get('message', {})
    content = message.get('content', [])

    texts = [item.get('text', '').strip() for item in content if isinstance(item, dict) and item.get('text')]
    if not texts:
        raise RuntimeError(f'Unexpected Bedrock response: {payload}')
    return '\n'.join(texts)
