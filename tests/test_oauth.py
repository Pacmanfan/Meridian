"""OAuth 1.0a signing (MER-ACQ-011): published test vectors and a cross-check."""

import re
import unittest
from urllib.parse import unquote

from meridian.data.providers.etrade.oauth import (
    ConsumerCredentials, authorization_header, base_string_uri, hmac_sha1, parse_token_response,
    percent_encode, signature_base_string)


class OAuthSigningTest(unittest.TestCase):
    def test_published_hmac_sha1_example(self):
        # The HMAC-SHA1 example of the OAuth Core 1.0 specification (appendix A.5).
        params = {"oauth_consumer_key": "dpf43f3p2l4k3l03", "oauth_token": "nnch734d00sl2jdk",
                  "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": "1191242096",
                  "oauth_nonce": "kllo9940pd9333jh", "oauth_version": "1.0"}
        base = signature_base_string("GET", "http://photos.example.net/photos?file=vacation.jpg&size=original",
                                     params)
        self.assertEqual(base, (
            "GET&http%3A%2F%2Fphotos.example.net%2Fphotos&file%3Dvacation.jpg%26oauth_consumer_key"
            "%3Ddpf43f3p2l4k3l03%26oauth_nonce%3Dkllo9940pd9333jh%26oauth_signature_method%3DHMAC-SHA1"
            "%26oauth_timestamp%3D1191242096%26oauth_token%3Dnnch734d00sl2jdk%26oauth_version%3D1.0"
            "%26size%3Doriginal"))
        self.assertEqual(hmac_sha1(base, "kd94hf93k423kf44", "pfkkdhi9sl3r4s00"), "tR3+Ty81lMeYAr/Fid0kMTYa/WM=")

    def test_percent_encoding_rfc5849(self):
        self.assertEqual(percent_encode("Ladies + Gentlemen"), "Ladies%20%2B%20Gentlemen")
        self.assertEqual(percent_encode("An encoded string!"), "An%20encoded%20string%21")
        self.assertEqual(percent_encode("Dogs, Cats & Mice"), "Dogs%2C%20Cats%20%26%20Mice")
        self.assertEqual(percent_encode("☃"), "%E2%98%83")
        self.assertEqual(percent_encode("-._~"), "-._~")

    def test_base_string_uri(self):
        self.assertEqual(base_string_uri("HTTPS://API.Etrade.com:443/v1/accounts/list.json?x=1"),
                         "https://api.etrade.com/v1/accounts/list.json")
        self.assertEqual(base_string_uri("http://example.com:8080/r"), "http://example.com:8080/r")

    def test_header_signature_verifies_and_includes_query(self):
        consumer = ConsumerCredentials("ckey", "csecret")
        url = "https://apisb.etrade.com/v1/accounts/abc/orders.json?count=100&marker=m%201"
        header = authorization_header("GET", url, consumer, token="tok", token_secret="tsec",
                                      timestamp=1765206000, nonce="fixednonce")
        fields = dict(re.findall(r'(\w+)="([^"]*)"', header))
        self.assertEqual(fields["oauth_signature_method"], "HMAC-SHA1")
        params = {k: unquote(v) for k, v in fields.items() if k.startswith("oauth_")}
        expected = hmac_sha1(signature_base_string("GET", url, params), "csecret", "tsec")
        self.assertEqual(unquote(fields["oauth_signature"]), expected)
        # The query parameters are part of the signature.
        other = hmac_sha1(signature_base_string("GET", url.replace("count=100", "count=50"), params),
                          "csecret", "tsec")
        self.assertNotEqual(other, expected)

    def test_request_token_header_carries_oob_callback(self):
        header = authorization_header("GET", "https://api.etrade.com/oauth/request_token",
                                      ConsumerCredentials("ckey", "csecret"),
                                      extra={"oauth_callback": "oob"}, timestamp=1, nonce="n")
        self.assertIn('oauth_callback="oob"', header)
        self.assertNotIn("oauth_token=", header)

    def test_matches_independent_implementation(self):
        try:
            from oauthlib.oauth1 import Client
        except ImportError:
            self.skipTest("oauthlib not installed")
        url = "https://apisb.etrade.com/v1/market/quote/AAPL,MSFT.json?detailFlag=ALL"
        client = Client("ckey", client_secret="csecret", resource_owner_key="tok",
                        resource_owner_secret="tsec", nonce="abc123", timestamp="1765206000")
        _, headers, _ = client.sign(url, "GET")
        theirs = unquote(dict(re.findall(r'(\w+)="([^"]*)"', headers["Authorization"]))["oauth_signature"])
        ours_header = authorization_header("GET", url, ConsumerCredentials("ckey", "csecret"), token="tok",
                                           token_secret="tsec", extra={"oauth_version": "1.0"},
                                           timestamp=1765206000, nonce="abc123")
        ours = unquote(dict(re.findall(r'(\w+)="([^"]*)"', ours_header))["oauth_signature"])
        self.assertEqual(ours, theirs)

    def test_parse_token_response(self):
        data = parse_token_response(b"oauth_token=a%2Bb&oauth_token_secret=c&oauth_callback_confirmed=true")
        self.assertEqual(data, {"oauth_token": "a+b", "oauth_token_secret": "c",
                                "oauth_callback_confirmed": "true"})

    def test_credentials_repr_hides_values(self):
        self.assertNotIn("csecret", repr(ConsumerCredentials("ckey", "csecret")))


if __name__ == "__main__":
    unittest.main()
