# Spice Route Kitchen: serverless food ordering on AWS

An online ordering system for a (fictional) Kerala restaurant. Customers browse the menu, order for cash on delivery, and track their order live. There are **no servers**: the website is served from **S3 through CloudFront**, and the API runs on **API Gateway + Lambda** with orders stored in **DynamoDB**. The whole stack is defined in one **AWS SAM** template and deployed by **GitHub Actions**.

When nobody is ordering, it costs almost nothing. That's the point of serverless.

## Architecture

```mermaid
flowchart LR
    C[Customer browser] -- HTTPS --> CF[CloudFront CDN]
    CF -- Origin Access Control --> S3[(S3 bucket<br/>private website files)]
    C -- fetch /menu, /orders --> API[API Gateway<br/>HTTP API, throttled]
    API --> L1[Lambda: menu]
    API --> L2[Lambda: create order]
    API --> L3[Lambda: track order]
    K[Kitchen staff] -- x-admin-key --> API --> L4[Lambda: update status]
    L2 & L3 & L4 --> DB[(DynamoDB<br/>orders, TTL 90 days)]
    GH[GitHub Actions] -- OIDC --> CFN[CloudFormation / SAM]
```

## Features

- Menu by category with veg and non-veg markers and a veg-only filter
- Cart saved in the browser, with free delivery over ₹500 (₹40 below that)
- Prices are always taken from the server-side menu, so a modified request can't change what you pay
- Indian mobile number validation, and short order codes like `3FA9C21B` that are easy to read over the phone
- Order tracking shows a masked phone number and no address, so a guessed code leaks nothing sensitive
- Kitchen status updates (`received → preparing → out_for_delivery → delivered`) behind a secret header, checked with a constant-time comparison
- DynamoDB on-demand billing, point-in-time recovery, and a TTL that deletes orders after 90 days
- API throttling, X-Ray tracing, and Lambda on ARM (Graviton) for lower cost
- Private S3 bucket that only CloudFront can read (Origin Access Control), with HTTPS redirect and HTTP/3

## Tech stack

| Area | Tools |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript |
| API | AWS API Gateway (HTTP API), AWS Lambda (Python 3.12) |
| Data | Amazon DynamoDB |
| Hosting | Amazon S3 + CloudFront |
| IaC | AWS SAM / CloudFormation |
| CI/CD | GitHub Actions with OIDC |
| Testing | pytest + moto (mocked DynamoDB), cfn-lint |

## Run the tests

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v
cfn-lint template.yaml
```

## Deploy

### By hand

Needs the AWS CLI and [SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).

```bash
sam build
sam deploy --guided          # choose a strong AdminKey when asked
```

Then publish the website using the stack outputs:

```bash
# put the ApiUrl output into site/config.js in place of __API_URL__, then:
aws s3 sync site/ s3://<SiteBucketName>/ --delete
```

Open the `SiteUrl` output.

### Automatically with GitHub Actions

1. Create the deploy role once:
   ```bash
   aws cloudformation deploy --template-file infra/github-oidc-role.yaml \
     --stack-name spice-route-github-role --capabilities CAPABILITY_NAMED_IAM
   ```
   If another project already created the GitHub OIDC provider in this account, add `--parameter-overrides CreateOidcProvider=false`.
2. In GitHub repo settings, add the secrets `AWS_DEPLOY_ROLE_ARN` (from the stack output) and `ADMIN_KEY`, and the variable `DEPLOY_ENABLED=true`.
3. Push to `main`. The workflow tests, deploys the stack, uploads the site with the real API URL, clears the CloudFront cache and smoke-tests the live API.

### Update an order's status (kitchen)

```bash
curl -X PATCH "$API_URL/orders/3FA9C21B/status" \
  -H "x-admin-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"status": "preparing"}'
```

### Clean up

```bash
aws s3 rm s3://<SiteBucketName> --recursive
sam delete
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/menu` | Menu grouped by category |
| POST | `/orders` | `{name, phone, address, items: [{id, quantity}]}` → order with code and total |
| GET | `/orders/{orderId}` | Track an order |
| PATCH | `/orders/{orderId}/status` | Kitchen only, needs the `x-admin-key` header |

## Author

**Jithin Jacob Mathew**, B.Tech CSE, VIT Bhopal · [GitHub](https://github.com/jithinjacob07)
