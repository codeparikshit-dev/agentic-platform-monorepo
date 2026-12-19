import unittest
from urllib.parse import urlsplit

class LocalEndpointPolicy(unittest.TestCase):
    def test_expected_gateway_route(self):
        endpoint=urlsplit("http://billing:8000/mcp")
        self.assertEqual((endpoint.hostname,endpoint.port,endpoint.path),("billing",8000,"/mcp"))

if __name__=="__main__":
    unittest.main()
