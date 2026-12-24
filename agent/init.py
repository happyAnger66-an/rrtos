import json,urllib.request
with urllib.request.urlopen("http://127.0.0.1:18091/v1/models",timeout=5) as response:
 assert "Qwen3-VL-8B-Instruct-FP8" in [m['id'] for m in json.load(response)['data']]
