"""Token prices used to estimate cost.

USD per 1 million tokens. Prices change: check https://openai.com/api/pricing
and update these numbers if needed. They only affect the cost columns in reports,
and every report records the prices it used.
"""

PRICES_PER_MILLION = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = PRICES_PER_MILLION.get(model)
    if price is None:
        return 0.0
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
