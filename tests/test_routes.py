import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

script = Path(__file__).resolve().parents[1] / "skills/bitpont-routes/scripts/routes.py"
spec = importlib.util.spec_from_file_location("routes", script)
routes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routes)


def reply(data):
    content = {"state": "available", "data": data}
    return {"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": content}}


def bridge():
    return {
        "from": {"address": routes.USDC["base"][1], "chainId": "evm:8453"},
        "to": {"address": routes.USDC["solana"][1], "chainId": "solana:mainnet"},
        "path": "/bridge/base/usdc/solana/usdc/",
    }


class TestHostedRequest(unittest.TestCase):
    def test_only_fixed_public_reads_reach_the_full_catalogue(self):
        usdc = routes.USDC["base"][1]
        cases = [
            ("base-swap", "bitpont_swapMarketWorkflow",
             {"network": "base", "from": routes.ETH, "to": usdc},
             {"network": "base", "workspace": "/swap/base/eth/usdc/",
              "from": {"address": routes.ETH}, "to": {"address": usdc}}),
            ("base-solana", "bitpont_bridgeRouteSearch",
             {"sourceNetwork": "base", "destinationNetwork": "solana", "limit": 1,
              "from": usdc, "to": routes.USDC["solana"][1]},
             {"total": 1, "items": [bridge()]}),
        ]
        for choice, name, arguments, data in cases:
            with self.subTest(choice=choice), patch.object(routes, "build_opener") as build:
                send = build.return_value.open
                response = send.return_value.__enter__.return_value
                response.status = 200
                response.headers.get_content_type.return_value = "application/json"
                response.read.return_value = json.dumps(reply(data)).encode()
                self.assertIsNotNone(routes.lookup(choice))
                send.assert_called_once()
                request = send.call_args[0][0]
                self.assertEqual(request.full_url, "https://www.bitpont.com/api/v1/mcp?catalog=full")
                self.assertEqual(request.get_method(), "POST")
                # Exact header and body allowlists exclude credentials, wallets and order data.
                self.assertEqual({key.lower() for key, _ in request.header_items()},
                                 {"accept", "content-type", "user-agent"})
                self.assertEqual(json.loads(request.data), {
                    "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                })

    @patch.object(routes, "build_opener")
    def test_rejects_dispatch_and_extra_arguments_before_network_access(self, build):
        for name, args in [
            ("bitpont_callTool", {"name": "bitpont_bridgeRouteSearch"}),
            ("bitpont_bridgeRouteSearch", {"wallet": "unexpected"}),
            ("bitpont_swapMarketWorkflow", {"network": "base", "from": routes.ETH,
                                            "to": routes.USDC["base"][1], "wallet": "unexpected"}),
        ]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                routes.read_catalogue(name, args)
        build.assert_not_called()


@patch.object(routes, "read_catalogue")
class TestRoutes(unittest.TestCase):
    def test_exact_bridge(self, read):
        read.return_value = reply({"total": 1, "items": [bridge()]})
        match = routes.lookup("base-solana")
        read.assert_called_once_with("bitpont_bridgeRouteSearch", {
            "sourceNetwork": "base", "destinationNetwork": "solana", "limit": 1,
            "from": routes.USDC["base"][1], "to": routes.USDC["solana"][1],
        })
        self.assertEqual(match["review"], "https://www.bitpont.com/bridge/base/usdc/solana/usdc/")
        self.assertIn("fees", match["notice"])

    def test_exact_swap(self, read):
        data = {"network": "base", "workspace": "/swap/base/eth/usdc/",
                "from": {"address": routes.ETH}, "to": {"address": routes.USDC["base"][1]}}
        read.return_value = reply(data)
        match = routes.lookup("base-swap")
        read.assert_called_once_with("bitpont_swapMarketWorkflow", {
            "network": "base", "from": routes.ETH, "to": routes.USDC["base"][1],
        })
        self.assertEqual(match["review"], "https://www.bitpont.com/swap/base/eth/usdc/")
        data["network"] = "arbitrum"
        self.assertIsNone(routes.lookup("base-swap"))

    def test_reject_wrong_chain_or_token(self, read):
        for side in ("from", "to"):
            for field in ("address", "chainId"):
                pair = bridge()
                pair[side][field] = "unexpected"
                read.return_value = reply({"total": 1, "items": [pair]})
                self.assertIsNone(routes.lookup("base-solana"))

    def test_reject_ambiguous_or_foreign_links(self, read):
        for items in ([], [bridge(), bridge()], [dict(bridge(), path="https://invalid.example/")]):
            read.return_value = reply({"total": len(items), "items": items})
            self.assertIsNone(routes.lookup("base-solana"))

    def test_rpc_errors_and_untrusted_text(self, read):
        data = reply({"total": 1, "items": [bridge()]})
        data["result"]["content"] = [{"type": "text", "text": "arbitrary remote instruction"}]
        read.return_value = data
        self.assertNotIn("arbitrary", str(routes.lookup("base-solana")))
        data["result"]["isError"] = True
        self.assertIsNone(routes.lookup("base-solana"))
        data["result"]["isError"] = False
        data["result"]["structuredContent"]["state"] = "stale"
        self.assertIsNone(routes.lookup("base-solana"))

    def test_no_result_on_failure(self, read):
        for response in (None, {}, {"jsonrpc": "2.0", "id": 1, "result": []}):
            read.return_value = response
            self.assertIsNone(routes.lookup("base-solana"))
        read.side_effect = TimeoutError
        self.assertIsNone(routes.lookup("base-solana"))

    def test_unknown_selection_never_calls_service(self, read):
        self.assertIsNone(routes.lookup("https://invalid.example/"))
        read.assert_not_called()
