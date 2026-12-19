import os, sys, json, requests

url_t, train = sys.argv[1], sys.argv[2]
key = os.environ["PROVIDER_KEY"]
header = os.getenv("PROVIDER_KEY_HEADER", "Authorization")
value = f"Bearer {key}" if header.lower() == "authorization" else key
r = requests.get(url_t.format(train_no=train), headers={header: value}, timeout=20)
print("HTTP", r.status_code)
try:
    data = r.json()
except ValueError:
    sys.exit("Not JSON: " + r.text[:300])
os.makedirs("tools", exist_ok=True)
json.dump(data, open("tools/sample_response.json", "w"), indent=2)
print(json.dumps(data, indent=2)[:1500])
