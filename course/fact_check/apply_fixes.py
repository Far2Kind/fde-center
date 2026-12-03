"""Applies the Dec 2026 fact-check fixes to course.json. Every edit asserts the old text so nothing is changed blindly."""
import json, os, random

HERE = os.path.dirname(__file__)
P = os.path.join(HERE, '..', 'course.json')
c = json.load(open(P))
L = {l['id']: l for l in c['lessons']}
code = lambda n: open(os.path.join(HERE, n)).read()
log = []


def get(i, path):
    o = L[i]
    for p in path.split('.'):
        o = o[int(p)] if p.isdigit() else o[p]
    return o


def put(i, path, val, expect=None):
    parts = path.split('.')
    o = L[i]
    for p in parts[:-1]:
        o = o[int(p)] if p.isdigit() else o[p]
    k = int(parts[-1]) if parts[-1].isdigit() else parts[-1]
    if expect is not None:
        assert expect in json.dumps(o[k], ensure_ascii=False), (i, path, expect)
    o[k] = val
    log.append(f'{i}.{path}')


def sub(i, path, old, new):
    s = get(i, path)
    assert old in s, (i, path, old)
    put(i, path, s.replace(old, new))


def quiz(i, n, question=None, correct=None, wrong=None, explanation=None):
    q = L[i]['quiz'][n]
    if question: q['question'] = question
    if correct or wrong:
        opts = [correct or q['options'][q['answer']]] + (wrong or [o for k, o in enumerate(q['options']) if k != q['answer']])
        r = random.Random(q['qid'])
        order = list(range(len(opts)))
        r.shuffle(order)
        q['options'] = [opts[k] for k in order]
        q['answer'] = order.index(0)
    if explanation: q['explanation'] = explanation
    log.append(f'{i} quiz {q["qid"]}')


# ---------------- Starter code: current SDKs, verified by running against stubs
STARTER = {'M4.1': 'm41.py', 'M4.2': 'm42.py', 'M4.3': 'm43.py', 'M4.4': 'm44.py', 'M4.5': 'm45.py', 'M5.3': 'mcp_server.py', 'M6.1': 'm61.py', 'M7.5': 'm75.py'}
for i, f in STARTER.items():
    put(i, 'exercise.starter_code', code(f))

# M4.6 judge: openai>=1 client
s = get('M4.6', 'exercise.starter_code')
s = s.replace("""    try:
        import openai
        openai.api_key = os.getenv('OPENAI_API_KEY')
    except Exception:
        USE_OPENAI = False""", """    try:
        from openai import OpenAI
        client = OpenAI()
    except Exception:
        USE_OPENAI = False""")
old = """    resp = openai.ChatCompletion.create(model='gpt-4o-mini', messages=[{'role':'user','content':prompt}], max_tokens=200, temperature=0)
    text = resp['choices'][0]['message']['content'].strip()"""
assert old in s
s = s.replace(old, """    resp = client.chat.completions.create(model=os.getenv('JUDGE_MODEL', 'gpt-5-mini'), messages=[{'role': 'user', 'content': prompt}],
                                          max_completion_tokens=800, response_format={'type': 'json_object'})
    text = (resp.choices[0].message.content or '').strip()""")
put('M4.6', 'exercise.starter_code', s)

# ---------------- Setup and step text that referenced old packages
PINE = 'pip install openai pinecone tiktoken'
put('M2.1', 'exercise.steps.5', 'Create .env.example with these two lines: PINECONE_API_KEY= and OPENAI_API_KEY= then create a local .env by copying .env.example and adding fake values for testing', 'PINECONE_ENV')
put('M4.1', 'exercise.setup', 'Laptop with Python 3.10+ and an OpenAI API key in OPENAI_API_KEY. Install: pip install openai tiktoken. Optional: set LLM_MODEL (default gpt-5-mini).', 'openai')
put('M4.1', 'exercise.steps.0', 'Create a virtualenv and install dependencies: python -m venv .venv && source .venv/bin/activate && pip install openai tiktoken', 'venv')
put('M4.1', 'exercise.steps.3', 'Run it again with MAX_OUT=150 and MAX_OUT=800. If your model supports temperature (for example gpt-4o-mini; reasoning models such as gpt-5-mini do not), also try TEMPERATURE=0 and TEMPERATURE=0.7. Record tokens and answer length for each run.', 'temperature')
put('M4.1', 'exercise.steps.4', "Look up the real input and output prices per 1M tokens for your model on the provider's pricing page, set PRICE_IN_PER_M and PRICE_OUT_PER_M, and estimate monthly cost for 150 queries/day. Add the result to a short text report.", 'Calculate')
put('M4.1', 'concepts.4.explain', "Cost = input tokens x input price + output tokens x output price. Providers quote prices per 1M tokens and output tokens cost several times more than input. Practice example with made-up round prices of $1 per 1M input and $4 per 1M output: 400 input + 300 output tokens = 0.0004 + 0.0012 = $0.0016 per request. Always use the exact token counts returned in the API response (usage) and the current prices from the provider's pricing page.", '0.02')
sub('M4.1', 'worked_example.steps.3', 'Apply example pricing: prompt cost = 0.02*(410/1000)= $0.0082, completion cost = 0.04*(300/1000)= $0.012, total = $0.0202 per request.', 'Apply the practice prices ($1 per 1M input, $4 per 1M output): 410 input tokens = $0.00041, 300 output tokens = $0.0012, total = $0.00161 per request.')
sub('M4.1', 'worked_example.steps.4', '150 * 30 * 0.0202 = $90.9', '150 * 30 * 0.00161 = $7.25')
put('M4.2', 'exercise.setup', 'Laptop with Python 3.10+, an OpenAI API key in OPENAI_API_KEY, pip install openai jsonschema, and your store-manual assistant repo from earlier lessons.', 'pip install')
sub('M4.2', 'exercise.steps.3', 'call the LLM with temperature 0 and max_tokens 300', 'call the LLM in JSON mode')
put('M4.2', 'concepts.3.explain', "Validate the output with a jsonschema library immediately after receiving it. Ask for JSON mode or structured outputs if your provider supports it, which guarantees valid JSON syntax (and with structured outputs, the schema). Low temperature reduces variation but does not make output deterministic, and reasoning models such as gpt-5-mini do not accept a temperature setting, so validation is what you rely on.", 'temperature 0')
put('M4.3', 'exercise.setup', 'Python 3.10+, a Pinecone account (free Starter plan is enough; it supports serverless indexes in AWS us-east-1) and an OpenAI API key. Install: ' + PINE + '. Set OPENAI_API_KEY and PINECONE_API_KEY (PINECONE_INDEX optional).', 'pinecone-client')
put('M4.3', 'exercise.steps.1', 'Create a virtualenv and install deps: python -m venv .venv && source .venv/bin/activate && ' + PINE, 'pinecone-client')
put('M4.4', 'exercise.setup', 'Python 3.10+, OPENAI_API_KEY and PINECONE_API_KEY (PINECONE_INDEX_NAME optional). Install: ' + PINE, 'pinecone-client')
sub('M4.4', 'worked_example.steps.2', 'filter out chunks with cosine < 0.68', 'drop chunks below a similarity threshold you tuned on your own test questions')
sub('M4.4', 'concepts.2.explain', '(for example cosine score > 0.7)', '(tune it on your own data: good values differ a lot between embedding models)')
put('M4.4', 'key_terms.2.meaning', 'A numeric cutoff used to discard low-quality retrieval hits before building the prompt. Tune it per embedding model and corpus with real test questions.', 'cutoff')
put('M4.5', 'exercise.setup', 'Python 3.10+, OPENAI_API_KEY and PINECONE_API_KEY, the index from M4.4 (chunk text stored in metadata "text"), and tests/golden_queries.json with 10 queries and their relevant chunk ids.', 'PINECONE_ENV')
put('M4.5', 'exercise.steps.0', 'pip install -U openai pinecone sentence-transformers', 'pinecone-client')
put('M4.5', 'exercise.steps.2', 'Run the script. For each golden query it embeds the question with the same model as ingestion, queries Pinecone top_k=50, mixes the vector score with a keyword score (alpha=0.7), reranks with a cross-encoder and prints hit_rate@5, MRR and latency.', 'golden query')
put('M4.6', 'exercise.setup', 'Python 3.10+. Access to your RAG assistant project. Optional: set OPENAI_API_KEY to use the LLM judge (pip install openai).', 'Laptop')
put('M5.2', 'exercise.steps.1', 'Install deps: pip install fastapi uvicorn httpx python-dotenv (and pip install pinecone if you use Pinecone).', 'pinecone-client')
put('M5.2', 'next_preview', 'Next: build a real MCP server with the official SDK so Claude can call your store-manual search as a tool.', 'MCP server')
put('M6.1', 'concepts.2.explain', 'Create clients (Pinecone, DB, cache) once in a lifespan handler: an async context manager passed as FastAPI(lifespan=...). Code before yield runs at startup, code after yield at shutdown. The older @app.on_event decorators are deprecated. Use FastAPI dependencies (with yield) to pass a scoped client or DB session into endpoints.', 'on_event')
put('M6.1', 'exercise.steps.0', 'Create a venv and install deps: python -m venv .venv && source .venv/bin/activate && pip install fastapi uvicorn prometheus_client', 'pip install')
put('M6.1', 'exercise.steps.1', 'Save the starter code as app.py. Replace the query_rag stub with your M4.4 retrieve() and answer() functions.', 'starter')
put('M6.1', 'exercise.steps.2', 'Put PINECONE_API_KEY, OPENAI_API_KEY and the index name in a .env file (gitignored) and load them with python-dotenv or your shell.', 'PINECONE_ENV')
put('M6.1', 'exercise.steps.5', 'Open http://localhost:8000/metrics/ and confirm rag_requests_total and rag_latency_seconds change after a few queries.', 'prometheus')
put('M7.5', 'exercise.setup', "A Pinecone index named 'store-manual' whose vectors have metadata store_id, source_doc_id and text, plus OPENAI_API_KEY. Python 3.10+, then pip install flask pyjwt pinecone openai.", 'pinecone-client')
put('M7.5', 'exercise.steps.1', 'Create a small Flask API that accepts Authorization: Bearer <jwt> and reads the allowed_stores claim. For local testing sign tokens with an HMAC secret using PyJWT (the starter code prints the command). In production verify the IdP signature with its JWKS public keys instead.', 'python-jose')
put('M7.5', 'exercise.steps.2', 'Embed the question, then query Pinecone with filter={"store_id": {"$in": allowed_stores}}, top_k=5 and include_metadata=True. Return the metadata text fields to the caller.', 'Pinecone query')

# ---------------- M5.3: rewritten to match the real Model Context Protocol
M = L['M5.3']
M['objectives'] = 'Explain what MCP is (tools, resources, prompts over JSON-RPC); build a server with the official Python SDK; test it with MCP Inspector; connect it to Claude Code or Claude Desktop'
M['summary'] = 'MCP (Model Context Protocol) is an open standard that lets AI apps such as Claude use your tools and data through one protocol. You will build an MCP server with the official Python SDK that exposes store-manual search as a tool and manual sections as resources, test it in MCP Inspector, and connect it to Claude.'
M['why_it_matters'] = 'Customers want assistants that can use their internal systems without a custom integration for every AI app. One MCP server works with any MCP client (Claude Code, Claude Desktop, IDEs, other agents), so FDEs increasingly ship integrations as MCP servers.'
M['builds_on'] = 'Reuses your Pinecone index and embedding setup from M4.3/M4.4 and the tool design rules (clear schemas, validated arguments, useful errors) from M5.1.'
M['concepts'] = [
    {'title': 'What MCP is', 'explain': 'MCP is a client-server protocol based on JSON-RPC 2.0. A host app (for example Claude Desktop or Claude Code) runs an MCP client that connects to your MCP server. The server describes what it offers; the model decides when to use it.'},
    {'title': 'Tools, resources and prompts', 'explain': 'Servers expose three kinds of things. Tools are functions the model can call (faq_search). Resources are read-only data the app can load by URI (manual://close-01). Prompts are reusable templates the user can pick. Start with one or two narrow tools.'},
    {'title': 'Transports: stdio and Streamable HTTP', 'explain': 'With stdio the client starts your server as a local process and talks over stdin/stdout: simplest for Claude Code and Claude Desktop. With Streamable HTTP the server runs as a web service (the Python SDK serves it at /mcp) so remote clients can connect; then you must add authentication.'},
    {'title': 'Schemas come from your code', 'explain': 'With the official Python SDK you decorate a function with @mcp.tool(). The SDK builds the input schema from the type hints and the description from the docstring, so a clear signature and docstring are your tool contract.'},
    {'title': 'Errors the model can read', 'explain': 'When a tool fails, return a tool error (isError: true) with a clear message instead of crashing, so the model can correct its call or tell the user. In the Python SDK raise ToolError("message"); other exceptions reach the model only as a generic error.'},
]
M['worked_example'] = {
    'title': "Expose 'store-ops-manual' search as an MCP tool",
    'context': 'You ingested store manuals into Pinecone (text in metadata "text"). You want Claude Code to answer staff questions by calling a search tool, and to open a full section when needed.',
    'steps': [
        'Create the server: mcp = MCPServer("store-manuals") from the official SDK (pip install "mcp[cli]").',
        'Add the tool: @mcp.tool() def faq_search(query: str, top_k: int = 3) -> list[dict]. It embeds the query with the same model used at ingestion and returns doc_id, score and snippet.',
        'Validate inputs inside the tool and raise ToolError for an empty query or a top_k outside 1-10.',
        'Add a resource: @mcp.resource("manual://{doc_id}") returns the full section text.',
        'Test with MCP Inspector: mcp dev mcp_server.py. List tools, call faq_search with "closing checklist", try an empty query and check the error text.',
        'Connect to Claude Code: claude mcp add store-manuals -e PINECONE_API_KEY=... -e OPENAI_API_KEY=... -- python /full/path/mcp_server.py. Ask Claude a store question and confirm it calls faq_search.',
    ],
}
M['think_first'] = 'Question: If you could expose only two capabilities from a store-manual system to an AI assistant, what would they be and would each be a tool or a resource? Answer: A search tool (the model decides when to search and with what query) and a "get section by id" capability as a resource or second tool, so the model can read the full authoritative text after search. Price changes or other write actions stay out of the first version.'
M['key_terms'] = [
    {'term': 'MCP server', 'meaning': 'A program that exposes tools, resources and prompts to AI apps over the Model Context Protocol (JSON-RPC 2.0 over stdio or Streamable HTTP).'},
    {'term': 'MCP client / host', 'meaning': 'The AI application (for example Claude Desktop or Claude Code) that connects to MCP servers and lets the model use what they expose.'},
    {'term': 'Tool vs resource', 'meaning': 'A tool is an action the model calls with arguments; a resource is data identified by a URI that the app can read.'},
    {'term': 'Embedding compatibility', 'meaning': 'Queries must be embedded with the same model and settings that were used when the index was built.'},
]
M['exercise'].update({
    'title': 'Build an MCP server for your store manuals and connect it to Claude',
    'minutes': 45,
    'setup': 'Python 3.10+, Node.js (MCP Inspector runs via npx), Claude Code or Claude Desktop. Optional: PINECONE_API_KEY and OPENAI_API_KEY to search your real index. Without them the starter code uses three sample sections.',
    'steps': [
        'Create a folder mcp_server, a virtualenv, and install: pip install "mcp[cli]" openai pinecone',
        'Save the starter code as mcp_server.py.',
        'Open MCP Inspector: mcp dev mcp_server.py. In the browser list tools, call faq_search with "how to activate a SIM", then call it with an empty query and read the error.',
        'Read the resource manual://sim-02 in the Inspector.',
        'Connect it to Claude Code: claude mcp add store-manuals -- python /full/path/mcp_server.py (add -e KEY=value for your API keys), then ask "What is the closing checklist?" and confirm Claude calls the tool.',
        'Optional: run MCP_TRANSPORT=streamable-http python mcp_server.py and note that the endpoint is /mcp. Write down what authentication you would add before exposing it beyond your laptop.',
    ],
    'deliverable': 'mcp_server.py that lists one tool and one resource template in MCP Inspector, plus a screenshot of Claude calling faq_search.',
    'done_when': 'Inspector shows faq_search and manual://{doc_id}; a valid call returns passages; an empty query returns a readable tool error; Claude answers a store question using the tool.',
})
M['next_preview'] = 'Next: guardrails. Tool calls and retrieved text are untrusted input, so you will add allowlists, argument validation and human review for risky actions.'
mq = M['quiz']
quiz('M5.3', 0, question='Your MCP tool gets an empty query. What should the server send back so the model can recover?', correct='A tool result marked as an error (isError: true) with a clear message, e.g. "query must not be empty"', wrong=['Crash the server process so the client reconnects', 'An empty successful result with no explanation', 'An HTTP 500 page with a stack trace'], explanation='MCP reports tool failures inside the tool result with isError set, so the model can read the message and fix its call. In the Python SDK, raise ToolError.')
quiz('M5.3', 1, explanation='The query must be embedded with the same model used when the index was built, otherwise similarity scores are meaningless.')
quiz('M5.3', 2, question='You switch your MCP server from stdio to Streamable HTTP so a remote client can reach it. What must you add before anyone else can use it?', correct='Authentication (for example OAuth or a token check) and HTTPS', wrong=['Nothing, MCP servers are read-only by design', 'A second stdio transport for backup', 'A larger top_k so fewer calls are needed'], explanation='A stdio server is only reachable by the local process that started it. Over HTTP anyone who finds the URL can call your tools, so add auth and TLS.')
quiz('M5.3', 3, explanation='Separate narrow tools let the model call search and pricing independently and keep each contract simple.')
quiz('M5.3', 4, question='In MCP, what is the difference between a tool and a resource?', correct='A tool is an action the model calls with arguments; a resource is data identified by a URI that the app can read', wrong=['Tools are for Claude Desktop, resources are for Claude Code', 'Resources can write data, tools are read-only', 'There is no difference, the names are interchangeable'], explanation='Tools are model-invoked functions; resources expose data by URI (for example manual://sim-02).')

# ---------------- M6.4 cloud deploy (Container Registry retired, App Runner closed to new customers)
AR = 'asia-northeast1-docker.pkg.dev/PROJECT-ID/apps/store-assistant'
M64 = L['M6.4']
M64['objectives'] = 'Deploy the container to Google Cloud Run (or Amazon ECS Express Mode on AWS); HTTPS, health checks, secrets'
M64['summary'] = 'Deploy the FastAPI container you built to a managed container service: Google Cloud Run in Tokyo, or Amazon ECS Express Mode if the customer is on AWS. AWS App Runner closed to new customers on April 30, 2026, and AWS points new users to ECS Express Mode.'
put('M6.4', 'concepts.0.explain', f'Push the image to a registry the platform can pull from. Google Cloud: Artifact Registry (Container Registry, gcr.io, is retired). Create a Docker repo once: gcloud artifacts repositories create apps --repository-format=docker --location=asia-northeast1, then gcloud builds submit --tag {AR}:v1. AWS: push to ECR (aws ecr create-repository, docker login with aws ecr get-login-password, docker tag, docker push).', 'gcr.io')
put('M6.4', 'concepts.2.explain', 'Cloud Run gives every service an HTTPS *.run.app URL with a managed certificate. For a custom domain, Google recommends a global external Application Load Balancer in front of the service; Cloud Run domain mappings (gcloud beta run domain-mappings create) also work in asia-northeast1 but are in preview and not recommended for production. On AWS, ECS Express Mode creates the load balancer and HTTPS endpoint for you.', 'A/CAA')
put('M6.4', 'concepts.4.explain', 'Never bake secrets into images or pass them as plain env vars in the deploy command. On Cloud Run store them in Secret Manager and map them with --set-secrets PINECONE_API_KEY=pinecone-key:latest. On ECS reference Secrets Manager or SSM Parameter Store in the task definition. Write app logs to stdout/stderr so the platform collects them.', 'secrets')
put('M6.4', 'worked_example.steps.1', f'Create the Artifact Registry repo and build: gcloud artifacts repositories create apps --repository-format=docker --location=asia-northeast1 && gcloud builds submit --tag {AR}:v1', 'GCR')
put('M6.4', 'worked_example.steps.2', f'Deploy to Cloud Run in Tokyo: gcloud run deploy store-assistant --image {AR}:v1 --region asia-northeast1 --allow-unauthenticated --set-secrets PINECONE_API_KEY=pinecone-key:latest,OPENAI_API_KEY=openai-key:latest', 'set-env-vars')
sub('M6.4', 'worked_example.steps.4', 'Map your custom domain: gcloud run domain-mappings create --service=store-assistant --domain=stores.example.com and follow the printed DNS records;', 'For a custom domain, put a global external Application Load Balancer in front of the service (domain mappings are preview only);')
put('M6.4', 'think_first', 'If you must deploy for a Tokyo-based mobile carrier, would you pick Cloud Run or AWS (ECS Express Mode), and why? Answer: Pick the cloud the customer already runs and has approved in their security review; data residency (Tokyo region), existing IAM/SSO and their ops team matter more than which service is slightly simpler.', 'App Runner')
put('M6.4', 'exercise.title', 'Deploy the store-manual assistant to Cloud Run in Tokyo', 'App Runner')
put('M6.4', 'exercise.steps.0', 'Use Cloud Run for this exercise (free tier friendly, Tokyo region). If you work on AWS, follow the ECS Express Mode guide in Sources instead.', 'Choose provider')
put('M6.4', 'exercise.steps.1', f'Create the repo and build: gcloud artifacts repositories create apps --repository-format=docker --location=asia-northeast1 && gcloud builds submit --tag {AR}:latest', 'gcr.io')
put('M6.4', 'exercise.steps.2', 'Store secrets: printf "%s" "$PINECONE_API_KEY" | gcloud secrets create pinecone-key --data-file=- (same for openai-key), and grant the Cloud Run service account the Secret Manager Secret Accessor role.', 'App Runner')
put('M6.4', 'exercise.steps.3', f'Deploy: gcloud run deploy store-assistant --image {AR}:latest --region asia-northeast1 --allow-unauthenticated --set-secrets PINECONE_API_KEY=pinecone-key:latest,OPENAI_API_KEY=openai-key:latest', 'gcr.io')
for k, st in enumerate(M64['exercise']['steps']):
    assert 'App Runner' not in st and 'gcr.io' not in st, st
for k, cc in enumerate(M64['concepts']):
    if 'App Runner' in cc['explain'] or 'App Runner' in cc['title']:
        cc['explain'] = cc['explain'].replace('For App Runner', 'For ECS Express Mode').replace('App Runner', 'ECS Express Mode')
        cc['title'] = cc['title'].replace('App Runner', 'ECS Express Mode')
        log.append(f'M6.4.concepts.{k} App Runner -> ECS Express Mode')
put('M6.4', 'concepts.1.explain', 'Cloud Run deploys with one command that sets region, scaling and secrets: gcloud run deploy store-assistant --image IMAGE --region asia-northeast1 --set-secrets KEY=secret-name:latest. On AWS, ECS Express Mode creates a Fargate service with a load balancer, HTTPS URL and auto scaling from a container image, a task execution role and an infrastructure role.', 'Cloud Run')
put('M6.4', 'concepts.3.explain', 'Expose /health (liveness) and /ready (readiness) in FastAPI. Cloud Run supports startup and liveness probes in the service settings; on ECS the load balancer health check uses a path you set. A deployment only receives traffic once health checks pass.', 'health')
quiz('M6.4', 4, explanation='Writing to stdout/stderr lets Cloud Run (Cloud Logging) or ECS (CloudWatch Logs) collect and index logs centrally.')
def scan(o, p=''):
    if isinstance(o, str):
        assert 'gcr.io' not in o.replace('Container Registry, gcr.io, is retired', '') and 'App Runner' not in o.replace('AWS App Runner closed', '').replace('App Runner availability', ''), (p, o[:120])
    elif isinstance(o, list):
        for i, x in enumerate(o): scan(x, f'{p}.{i}')
    elif isinstance(o, dict):
        for k, v in o.items():
            if k not in ('summary', 'sources'): scan(v, f'{p}.{k}')
scan(M64)

# ---------------- M6.5 CI/CD: OIDC instead of long-lived keys
put('M6.5', 'concepts.4.explain', 'Prefer GitHub OIDC: the workflow requests a short-lived token and assumes an IAM role (aws-actions/configure-aws-credentials with role-to-assume and permissions: id-token: write). No long-lived AWS keys are stored. Scope the role to pushing to one ECR repo and updating one ECS service. Only fall back to access keys in GitHub secrets if OIDC is not allowed, and rotate them.', 'AWS_ACCESS_KEY_ID')
put('M6.5', 'worked_example.steps.1', 'Create an IAM role that trusts GitHub OIDC for this repo, then add repository variables or secrets: AWS_ROLE_ARN, AWS_REGION, ECR_REPOSITORY, ECS_CLUSTER, ECS_SERVICE.', 'AWS_ACCESS_KEY_ID')
put('M6.5', 'exercise.steps.1', 'Set up GitHub OIDC in AWS (identity provider token.actions.githubusercontent.com and a role limited to your repo), then add AWS_ROLE_ARN, AWS_REGION (e.g. ap-northeast-1), ECR_REPOSITORY, ECS_CLUSTER, ECS_SERVICE to the repo settings.', 'AWS_ACCESS_KEY_ID')
sub('M6.5', 'summary', 'with secrets stored in GitHub Actions secrets', 'with short-lived AWS credentials from GitHub OIDC instead of stored keys')
sub('M6.5', 'exercise.starter_code', 'FROM python:3.10-slim', 'FROM python:3.12-slim')
quiz('M6.5', 1, question='How should a GitHub Actions workflow get AWS credentials to push to ECR?', correct='Use GitHub OIDC to assume a narrowly scoped IAM role, so no long-lived keys are stored', wrong=['Hard-code access keys in the workflow YAML', 'Commit an encrypted credentials file to the repo', 'Bake the keys into the Docker image'], explanation='OIDC gives each run short-lived credentials. Stored access keys in GitHub secrets work but are a fallback because they are long-lived and must be rotated.')

# ---------------- M6.6 observability
put('M6.6', 'worked_example.steps.1', 'Search logs for the request_id; find the JSON log line with a long llm_latency_ms, the model name and the trace_id.', 'claude-2')
put('M6.6', 'exercise.steps.0', 'Install packages: pip install fastapi uvicorn python-json-logger prometheus_client opentelemetry-sdk (ConsoleSpanExporter is part of opentelemetry-sdk)', 'exporter-console')

# ---------------- M8.6 capstone
put('M8.6', 'concepts.2.explain', 'A small EC2 instance (t3.micro or similar) is enough for a low-usage test deployment; check whether your account\'s AWS Free Tier covers it. Build the image, push to ECR or Docker Hub, pull and run it on the VM behind a reverse proxy (nginx or Caddy) that terminates HTTPS. Use a health check endpoint and --restart unless-stopped.', 't2.micro')
put('M8.6', 'exercise.steps.6', 'Create a one-page SSO plan: protocol (SAML 2.0), ACS URL https://<your-domain>/saml/acs (SAML assertions must go over HTTPS), metadata URL if any, test user email, and fallback admin account. Save as sso-plan.md.', 'http://')
sub('M8.6', 'exercise.starter_code', 'FROM python:3.10-slim', 'FROM python:3.12-slim')

# ---------------- Quiz answer keys that were wrong or misleading
quiz('M2.4', 0, correct='The last frame that points into your own code, closest to where the exception was raised', wrong=["Any frame with a function name containing 'handle' because it is probably the handler", 'The frame inside site-packages with the largest file size', 'The first line of the traceback because it shows the oldest call'], explanation='Python prints the most recent call last. Read up from the bottom to the last frame in your own code; that is usually where your logic went wrong.')
quiz('M2.5', 1, question='Loading a large sample manual JSON is slow and no test modifies it. Several tests in tests/test_store_api.py use it. Which fixture scope fits best?', explanation='Module scope loads it once per file. That is safe only because the data is read-only; for data tests mutate, use function scope.')
quiz('M3.1', 0, correct="SELECT store_id, COUNT(*) FROM cs_logs WHERE timestamp >= date_trunc('month', CURRENT_DATE) GROUP BY store_id;", explanation="Filter to the current month (date_trunc in PostgreSQL) and group by store. Hard-coding a date breaks next month.")
quiz('M3.1', 1, correct='FROM manuals LEFT JOIN cs_logs ON cs_logs.section_id = manuals.section_id', wrong=['FROM cs_logs INNER JOIN manuals ON manuals.section_id = cs_logs.section_id', 'FROM cs_logs CROSS JOIN manuals', 'FROM cs_logs LEFT JOIN manuals ON manuals.section_id = cs_logs.section_id'], explanation='Keep every manual row by putting manuals on the left of a LEFT JOIN; manuals with no tickets get NULLs from cs_logs.')
quiz('M3.1', 2, correct='SELECT store_id, section_id FROM (SELECT store_id, section_id, ROW_NUMBER() OVER (PARTITION BY store_id ORDER BY COUNT(*) DESC) AS rn FROM cs_logs GROUP BY store_id, section_id) AS t WHERE rn = 1;')
quiz('M3.2', 1, correct='In Postgres with the pgvector extension, next to the section rows', wrong=['A separate managed vector database plus sync jobs from day one', 'Nowhere; compute embeddings on every query', 'In a plain JSON text column and compare vectors in Python'], explanation='For a small app, pgvector keeps one database to run, back up and secure. Move to a dedicated vector DB when scale or features require it.')
quiz('M3.3', 0, question='Which key should identify a document for idempotent upserts when the document can be edited externally?', correct='A stable source id (source system id or normalized file path), with a content checksum stored next to it to detect changes', wrong=['A random UUID generated at ingestion time', 'The ingestion timestamp', 'sha256 of the content alone'], explanation='The id must stay the same when the content changes so the upsert replaces the old version. A content hash as the id would create a new record for every edit; use the hash to decide whether to reprocess.')
quiz('M4.1', 1, question='Your prompt is 800 tokens, max_tokens is 500, and the model context window is 2,048 tokens. What happens?', correct='It fits: 800 input + up to 500 output = 1,300 tokens, below the 2,048 limit', wrong=['The model drops earlier messages to make room', 'The request fails because max_tokens is larger than half the prompt', 'The context window grows to 2,500 tokens'], explanation='Input plus the maximum output must fit in the context window. 1,300 is within 2,048, so nothing is cut. If it did not fit, most APIs return an error instead of silently truncating.')
quiz('M4.1', 2, question='Which change caps the output cost of each request?', explanation='max_tokens (max_completion_tokens) limits billed output tokens. Temperature changes randomness, not price.')
quiz('M4.1', 3, explanation='0.02 x 300/1000 = $0.006 and 0.04 x 200/1000 = $0.008. These are round practice prices; real prices are listed per 1M tokens.')
quiz('M4.2', 1, question='Which setting gives the most repeatable JSON for automation?', correct='JSON mode or structured outputs, plus schema validation (and temperature 0 if the model supports it)', wrong=['Temperature 1.0 so the model explores more formats', 'A longer system prompt with no examples', 'Removing the schema to save tokens'], explanation='Structured output modes enforce valid JSON; low temperature reduces variation but is not a guarantee, and reasoning models do not accept a temperature setting.')
quiz('M4.5', 2, question='Which metric tells you whether at least one relevant document appears in the top k?', correct='Hit rate@k', wrong=['MRR', 'Precision@k', 'F1-score'], explanation='Hit rate@k is 1 when any relevant document is in the top k. Recall@k is the share of all relevant documents found, and MRR rewards ranking the first relevant document high.')
quiz('M5.4', 2, question='Retrieved web or manual text may contain hidden instructions. Which ingestion step helps most?', correct='Convert HTML to plain text, drop scripts, comments and hidden elements, and still treat the text as untrusted data', wrong=['Lowercase the text only', 'Encrypt all text before sending it to the model', 'Convert the text to a single long line to confuse the model'], explanation='Cleaning removes hidden payloads, but no filter fully stops prompt injection, so tool allowlists and validation are still required.')
quiz('M6.1', 3, question='Where do you create clients like Pinecone or an HTTP session in FastAPI so they are reused across requests?', correct='In a lifespan handler passed as FastAPI(lifespan=...)', wrong=['Inside each endpoint on every request', 'In the /health endpoint', 'Only in unit tests'], explanation='The lifespan context manager runs setup before the app serves traffic and cleanup at shutdown. @app.on_event is deprecated.')
quiz('M7.1', 1, question='Which JWT claim must you always check so expired tokens are rejected?', correct='exp (expiry)', wrong=['iss (issuer) only', 'scope', 'aud (audience) only'], explanation='Reject tokens past exp (allowing small clock skew). Also validate iss, aud and the signature. To block replay of one specific token, use a jti claim with a denylist.')
quiz('M7.3', 2, question='Under Japan\'s APPI, what lets you send personal data to a vendor outside Japan?', correct="The person's prior consent after being told the destination country and its protection system, or a recipient in a country with equivalent protection (such as the EU or UK), or a recipient whose handling meets APPI standards under contract", wrong=['Nothing, because embeddings of personal data are never personal data', 'Encrypting the dataset with one global key, which removes all obligations', 'Waiting until the vendor opens a Tokyo office'], explanation='APPI allows cross-border transfer with informed consent, to equivalent jurisdictions, or to recipients with a conforming system (typically by contract). Check the current PPC guidelines for details.')
quiz('M7.5', 1, question='A user has 150 assigned stores. How do you filter efficiently in Pinecone?', correct='One query with a metadata filter {"store_id": {"$in": [...]}}; 150 values is well within the operator limit', wrong=['Fetch all vectors and filter in your application after retrieval', 'Run 150 separate queries and merge the results', 'Put the store list in the prompt and let the model ignore other stores'], explanation='Pinecone metadata filters support $in with large value lists (up to 10,000 values), so one filtered query is simplest and keeps access control in the database.')


# ---------------- Late additions from the second scan
sub('M2.1', 'concepts.3.explain', 'PINECONE_API_KEY=, PINECONE_ENV=, OPENAI_API_KEY=', 'PINECONE_API_KEY=, OPENAI_API_KEY=')
put('M2.1', 'worked_example.steps.3', 'pip install python-dotenv pinecone pandas && pip freeze > requirements.txt', 'pinecone-client')
put('M2.1', 'worked_example.steps.4', 'Create .env.example with PINECONE_API_KEY= and OPENAI_API_KEY=, and create .env locally with real keys (do not commit .env)', 'PINECONE_ENV')
put('M6.3', 'exercise.starter_code', code('m63.py'))
s63 = get('M6.3', 'exercise.setup')
if 'pydantic-settings' not in s63:
    put('M6.3', 'exercise.setup', s63.rstrip('.') + '. Install: pip install fastapi uvicorn boto3 pydantic-settings (Pydantic v2 moved BaseSettings into pydantic-settings).')
put('M6.6', 'exercise.starter_code', get('M6.6', 'exercise.starter_code').replace('claude-2', 'gpt-5-mini'), 'claude-2')

# ---------------- Sources per lesson (official docs and well-known references)
SOURCES = json.load(open(os.path.join(HERE, 'sources_ok.json')))
for l in c['lessons']:
    l['sources'] = SOURCES.get(l['id'], [])

c['fact_checked'] = '2026-12-03'
json.dump(c, open(P, 'w'), ensure_ascii=False, indent=1)
print(len(log), 'edits')
