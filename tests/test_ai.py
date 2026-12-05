import json
import os
import unittest
from unittest.mock import patch
from leadrescue import ai

class Response:
    def __init__(self,text):self.text=text
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,limit):return json.dumps({"choices":[{"message":{"content":self.text}}]}).encode()

class AITests(unittest.TestCase):
    def setUp(self):
        self.lead={"name":"Amina Example","service":"Roof repair",
                   "message":"Could you send a quote for a roof inspection?"}
    def test_not_configured(self):
        with patch.dict(os.environ,{"LLM_BASE_URL":"","LLM_API_KEY":"","LLM_MODEL":""}):
            self.assertFalse(ai.configured())
            self.assertIsNone(ai.draft(self.lead))
    def test_block_insecure_remote_url(self):
        with patch.dict(os.environ,{"LLM_BASE_URL":"http://remote.example/v1",
                    "LLM_API_KEY":"test","LLM_MODEL":"test"}):
            with self.assertRaises(RuntimeError):ai.draft(self.lead)
    def test_draft_suggestion_is_unsent(self):
        with patch.dict(os.environ,{"LLM_BASE_URL":"https://example.ai/v1",
                    "LLM_API_KEY":"private-test","LLM_MODEL":"test-model"}), \
             patch("leadrescue.ai.urllib.request.urlopen",return_value=Response("Hi Amina, happy to discuss an inspection.")) as method:
            answer=ai.draft(self.lead)
        self.assertIn("Hi Amina",answer)
        req=method.call_args.args[0]
        self.assertEqual(req.full_url,"https://example.ai/v1/chat/completions")
        self.assertIn(b"Roof repair",req.data)

if __name__=="__main__":unittest.main()
