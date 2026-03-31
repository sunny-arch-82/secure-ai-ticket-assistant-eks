from decimal import Decimal
from typing import Any, Dict, List

import boto3
from botocore.exceptions import ClientError



def _resource(region: str):
    return boto3.resource('dynamodb', region_name=region)



def create_table_if_needed(table_name: str, region: str) -> None:
    dynamodb = _resource(region)
    existing = [table.name for table in dynamodb.tables.all()]
    if table_name in existing:
        return

    table = dynamodb.create_table(
        TableName=table_name,
        KeySchema=[{'AttributeName': 'ticket_id', 'KeyType': 'HASH'}],
        AttributeDefinitions=[{'AttributeName': 'ticket_id', 'AttributeType': 'S'}],
        BillingMode='PAY_PER_REQUEST',
    )
    table.wait_until_exists()



def save_ticket(table_name: str, region: str, item: Dict[str, Any]) -> None:
    table = _resource(region).Table(table_name)
    table.put_item(Item=item)



def _normalize(value: Any) -> Any:
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    return value



def get_recent_tickets(table_name: str, region: str, limit: int) -> List[Dict[str, Any]]:
    table = _resource(region).Table(table_name)
    try:
        response = table.scan(Limit=limit)
    except ClientError as exc:
        raise RuntimeError(exc.response['Error']['Message']) from exc

    items = response.get('Items', [])
    normalized = [_normalize(item) for item in items]
    normalized.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    return normalized[:limit]
