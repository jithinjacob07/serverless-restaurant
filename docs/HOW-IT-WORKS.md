# How it works (interview notes)

## "Explain it in 30 seconds."

It's a food-ordering system for a restaurant, built entirely serverless on AWS. The static website is in a private S3 bucket served through CloudFront. The browser calls an API Gateway HTTP API, which triggers one Lambda function per action, and orders are stored in DynamoDB. Everything is in one SAM template, and GitHub Actions deploys it using OIDC, so there are no stored AWS keys.

## Why serverless for a restaurant?

- Traffic is spiky: busy at lunch and dinner, close to zero at 3 a.m. Lambda and DynamoDB on-demand scale with requests and cost nothing when idle. An always-on EC2 instance would be paid for 24/7.
- There's no OS to patch and no capacity to plan.
- The trade-offs: **cold starts** (the first request after idle takes about 200–500 ms longer; Python on ARM with small packages keeps this low), a 15-minute maximum runtime, and some vendor lock-in.

## Request flow: placing an order

1. The browser sends `POST /orders` with the cart (item IDs and quantities only).
2. API Gateway applies throttling (20 requests a second, bursts of 50) and invokes `orders.create`.
3. The Lambda validates the name, an Indian mobile number (`^[6-9]\d{9}$`), the address, and each item and quantity.
4. **Prices come from `menu.json` on the server.** Any price the client sends is ignored, which prevents tampering.
5. It adds the delivery fee (free over ₹500), generates an 8-character code with `secrets.token_hex`, and writes to DynamoDB with `attribute_not_exists(orderId)` so a code collision can't overwrite another order.
6. It returns 201 with the order.

## DynamoDB design

- Partition key `orderId`. Every access pattern is "get or update one order by its code", so a single key fits perfectly.
- `PAY_PER_REQUEST`: no capacity planning.
- A **TTL** on `expiresAt` makes DynamoDB delete old orders for free after 90 days.
- To list today's orders for the kitchen, I'd add a GSI with partition key `status` and sort key `createdAt`.

## Security points

- The S3 bucket blocks all public access. Only CloudFront can read it, through **Origin Access Control** and a bucket policy limited to this distribution's ARN.
- Each Lambda gets least-privilege IAM through SAM policy templates (`DynamoDBReadPolicy` for tracking, `DynamoDBWritePolicy` for creating orders).
- The admin key is a `NoEcho` CloudFormation parameter and is checked with `hmac.compare_digest`, a constant-time comparison that prevents timing attacks. In production I'd use Cognito or an API Gateway JWT authorizer instead.
- Tracking masks the phone number and hides the address.
- GitHub uses OIDC, with the trust limited to this repo.

## Testing

`moto` fakes DynamoDB in memory, so the real handler code runs in tests (validation, pricing, masking, auth and the conditional update) with no AWS account. `cfn-lint` checks the template before deploy.

## The deploy pipeline

`test → sam build → sam deploy → read stack outputs → write API URL into site/config.js → s3 sync → CloudFront invalidation → curl /menu`

The invalidation is needed because CloudFront caches files at edge locations. Without it, users could keep getting the old `app.js`.

## What I'd add next

- Cognito login for kitchen staff, and a small kitchen dashboard
- A GSI plus DynamoDB Streams → Lambda → SNS to send an SMS when an order is placed
- Online payment with Razorpay through a webhook Lambda
- A custom domain with an ACM certificate on CloudFront, and Route 53
- CloudWatch alarms on Lambda errors and API 5xx

## Commands

```bash
pytest -v
sam build && sam local invoke MenuFunction      # run a function locally (needs Docker)
sam logs -n CreateOrderFunction --stack-name spice-route-kitchen --tail
sam delete
```
