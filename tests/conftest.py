import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "src"))

os.environ.update(
    AWS_DEFAULT_REGION="ap-south-1",
    AWS_ACCESS_KEY_ID="testing",
    AWS_SECRET_ACCESS_KEY="testing",
    ORDERS_TABLE="orders-test",
    ADMIN_KEY="kitchen-secret",
)


@pytest.fixture(autouse=True)
def dynamodb():
    with mock_aws():
        boto3.resource("dynamodb").create_table(
            TableName="orders-test",
            KeySchema=[{"AttributeName": "orderId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "orderId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        import common

        common._table = None  # make handlers pick up the mocked table
        yield
