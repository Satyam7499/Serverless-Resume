# Serverless Resume API on AWS

REST API that serves resume data (personal info, experience, education, skills, projects) using
**API Gateway -> Lambda (Python 3.12) -> DynamoDB**, protected by an **API key with a usage plan**
(rate limit, burst limit, daily quota). Everything is deployed by one AWS SAM / CloudFormation template.

```
client --x-api-key--> API Gateway (REST, prod stage, usage plan)
                           |  GET /resume, /resume/{personal|experience|education|skills|projects}
                           v
                      Lambda: resume_api.app  --Query-->  DynamoDB (pk, sk)
                                                              ^
 sam deploy --> CloudFormation custom resource --> Lambda: seeder reads src/data/resume.json
```

## Endpoints
| Method and path | Returns |
|---|---|
| `GET /resume` | All sections |
| `GET /resume/personal` | Name, headline, summary, contact links |
| `GET /resume/experience` | Work experience (document order) |
| `GET /resume/education` | Education |
| `GET /resume/skills` | Skills; optional `?category=Languages` (case-insensitive) |
| `GET /resume/projects` | Projects |

Status codes: `200` ok, `403` missing/invalid API key (API Gateway), `404` unknown category or no data,
`405` wrong method, `429` throttled / quota exceeded, `500` generic error (details only in CloudWatch).

## Requirement checklist
| Requirement | Where |
|---|---|
| RESTful API on API Gateway | `ResumeApi` in `template.yaml` (6 GET routes, CORS) |
| Python Lambda reading resume data from a JSON file | `src/data/resume.json` is the source of truth: the seeder Lambda loads it into DynamoDB; `DATA_SOURCE=json` makes the API Lambda read the file directly (`scripts/invoke_local.py`) |
| DynamoDB with partition + sort key | `ResumeTable`: `pk = RESUME#<id>`, `sk = <SECTION>#<index>#<slug>` (see `src/resume_api/items.py`). CLI alternative: `scripts/create_table_cli.sh` |
| API key + usage plan + throttling | `ResumeApiKey`, `ResumeUsagePlan` (rate, burst, daily quota), plus stage-level throttling |
| Infrastructure as Code | `template.yaml` (SAM). One command deploys table, API, Lambdas, roles, key, data |

## Run without AWS (tests and local call)
```bash
pip install -r requirements-dev.txt
pytest -q                                            # 25 tests (moto mocks DynamoDB)
cfn-lint template.yaml
python scripts/invoke_local.py /resume/skills category=Languages
```

## Deploy
Prerequisites: AWS CLI configured, [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).
```bash
scripts/deploy.sh resume-api         # sam validate, build, deploy; prints base URL and API key
scripts/smoke_test.sh resume-api     # expects 200 with key, 403 without/with a wrong key
```
Manual use:
```bash
curl -H "x-api-key: <KEY>" "<BASE_URL>/resume/experience"
curl "<BASE_URL>/resume"                                   # -> {"message":"Forbidden"} (403)
```
Show throttling: `python scripts/throttle_demo.py --url <BASE_URL> --key <KEY> -n 200`
(set `ThrottleRate=1 ThrottleBurst=2` via `--parameter-overrides` for a quick 429 demo).

Update the resume: edit `src/data/resume.json`, run `scripts/deploy.sh` again (seeder upserts new items
and removes deleted ones; bump `DataVersion` in the template if only the file changed and SAM reports no changes).

Delete everything: `sam delete --stack-name resume-api`.

## Customise before submitting
`resume.json` was filled from your saved profile. Replace the placeholders `email`, `github`, `linkedin`, `location`,
and add `period` (dates) to each experience entry (currently `null`). Check job titles and the graduation year.

## Design notes
* **Single-table key design:** one Query on `pk` returns the whole resume; `begins_with(sk, "SKILL#")` returns one section. The zero-padded index in the sort key preserves list order.
* **One API Lambda with a route table** instead of six near-identical functions: one cold start, one role, no duplicated code. Routes are keyed on API Gateway's `resource` path.
* **Least privilege:** API Lambda has read-only DynamoDB access to this table; seeder has write access only to this table.
* **Security:** API key required on all GETs (CORS preflight `OPTIONS` is exempt so browsers work), usage-plan throttle and quota, TLS-only endpoint, DynamoDB encryption and point-in-time recovery, errors never expose internals, `nosniff` header.
* **Cost:** on-demand DynamoDB, 128 MB arm64 Lambdas. Idle cost is about zero.
* **Seeder never hangs the stack:** it always answers CloudFormation, with FAILED plus a reason on error.
* **Limits:** an API key identifies a client for throttling; it is not user authentication. Use Cognito or IAM authorisers if you need real identity. Restrict `CorsAllowedOrigin` to your website in production.
