# Bitpont Routes for Agent Zero

Check a published swap or bridge using [Bitpont's hosted MCP service](https://www.bitpont.com/help/ai-agents/connect-bitpont-mcp/). The `bitpont-routes` skill checks a specific pair and returns a Bitpont review link only if the network, token addresses and path match.

## Install

In Agent Zero's Plugins settings, install from the repository URL `https://github.com/bitpont/agent-zero-bitpont` and enable Bitpont Routes for the intended profile. The plugin needs a Python 3 task runtime with outbound HTTPS. It uses only the standard library, has no configuration, and needs no API key or wallet.

## Try it

Ask “Check the Bitpont route for USDC from Base to Solana.” The helper looks for that mint and network pair and returns [the route for manual review](https://www.bitpont.com/bridge/base/usdc/solana/usdc/) if available. It cannot confirm live liquidity or a price. Unsupported pairs and mismatched responses produce no link.

| Request | Supported networks |
| --- | --- |
| Swap ETH for USDC | Base or Arbitrum |
| Bridge USDC | Ethereum to Base, Base to Arbitrum, or Base to Solana |

## Privacy, execution and fees

A lookup sends one public route query over HTTPS to `https://www.bitpont.com/api/v1/mcp?catalog=full`. The explicit catalogue keeps the two named reads available when the server default changes. The helper calls only `bitpont_swapMarketWorkflow` or `bitpont_bridgeRouteSearch`. It never uses the general dispatcher.

Bitpont receives the selected networks and asset identifiers, plus ordinary connection metadata. The helper sends no chat text or wallet data. It ignores remote instructions and never signs, submits or monitors transactions.

You decide whether to follow the link. Verify the networks, recipient, assets, minimum received and total costs on the live quote before signing anything. Bitpont maintains this plugin and may earn [fees](https://www.bitpont.com/fees/) on completed swaps and bridges. Network and provider costs can also apply. Your usual Agent Zero model charges may apply.

Disable or uninstall the plugin in Agent Zero to remove the skill. The helper stores no local state or credentials.

## Check the helper independently

From the repository root, run the offline tests and optionally make one public lookup.

```sh
python3 -m unittest discover -s tests
python3 skills/bitpont-routes/scripts/routes.py base-solana
```

This adapter is MIT licensed. The license covers this repository only.
