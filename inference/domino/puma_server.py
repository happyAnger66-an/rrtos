"""Use DOMINO/PUMA's policy code and websocket protocol on loopback only."""
import sys
import time
import torch
from PUMA.model.framework.base_framework import baseframework
from deployment.model_server.tools.websocket_policy_server import WebsocketPolicyServer


class Timed:
    def __init__(self, model):
        self.model = model

    def predict_action(self, *args, **kwargs):
        torch.cuda.synchronize()
        start = time.monotonic()
        data = self.model.predict_action(*args, **kwargs)
        torch.cuda.synchronize()
        return dict(data, model_ms=1000*(time.monotonic()-start),
                    peak_mib=torch.cuda.max_memory_allocated()/2**20)


if __name__ == "__main__":
    model = baseframework.from_pretrained(sys.argv[1]).to(torch.bfloat16).to("cuda").eval()
    server = WebsocketPolicyServer(policy=Timed(model), host="127.0.0.1", port=9001,
                                   idle_timeout=-1, metadata={"env": "domino"})
    print("ready", flush=True)
    server.serve_forever()
