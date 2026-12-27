"""Single-client, local-only Molmo2-8B inference for RUABench."""
import base64
import io
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import torch
import transformers
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor


@torch.inference_mode()
def infer(image, prompt):
    start = time.perf_counter()
    messages = [dict(role="user", content=[
        dict(type="text", text=prompt), dict(type="image", image=image)])]
    inputs = processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                           return_tensors="pt", return_dict=True)
    inputs = {k: v.to("cuda", dtype=torch.bfloat16 if v.is_floating_point() else v.dtype)
              for k, v in inputs.items()}
    torch.cuda.synchronize()
    ready = time.perf_counter()
    ids = model.generate(**inputs, max_new_tokens=48, do_sample=False)
    torch.cuda.synchronize()
    end = time.perf_counter()
    out = ids[0, inputs["input_ids"].shape[1]:]
    text = processor.tokenizer.decode(out, skip_special_tokens=True)
    return dict(raw=text, tokens=len(out), model_ms=(end-ready)*1000, service_ms=(end-start)*1000,
                peak_mib=torch.cuda.max_memory_allocated()/2**20)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        img = Image.open(io.BytesIO(base64.b64decode(request["png"]))).convert("RGB")
        data = json.dumps(infer(img, request["prompt"])).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"molmo2-8b")


if __name__ == "__main__":
    print(torch.__version__, transformers.__version__, torch.cuda.get_device_name())
    processor = AutoProcessor.from_pretrained("molmo", trust_remote_code=True, local_files_only=True)
    processor.image_processor.max_crops = 1
    model = AutoModelForImageTextToText.from_pretrained(
        "molmo", trust_remote_code=True, local_files_only=True, dtype=torch.bfloat16,
        device_map={"": "cuda:0"}).eval()
    for path in sys.argv[1:]:
        img = Image.open(path).convert("RGB")
        for prompt in ["Point to the center of the package.", "What is visible? Answer briefly."]:
            print(path, prompt, infer(img, prompt), flush=True)
    HTTPServer(("127.0.0.1", 18786), Handler).serve_forever()
