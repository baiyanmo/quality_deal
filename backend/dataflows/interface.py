import logging

from .alpha_feed import (
    get_balance_sheet as get_alpha_feed_balance_sheet,
    get_cashflow as get_alpha_feed_cashflow,
    get_fundamentals as get_alpha_feed_fundamentals,
    get_global_news as get_alpha_feed_global_news,
    get_income_statement as get_alpha_feed_income_statement,
    get_indicator as get_alpha_feed_indicator,
    get_insider_transactions as get_alpha_feed_insider_transactions,
    get_news as get_alpha_feed_news,
    get_stock as get_alpha_feed_stock,
)
from .config import get_config
from .errors import (
    NoMarketDataError,
    VendorNotConfiguredError,
    VendorRateLimitError,
)
from ..tools.fred import get_macro_data as get_fred_macro_data
from ..tools.polymarket import get_prediction_markets as get_polymarket_prediction_markets
from ..tools.alpha_feed_news import get_global_news as get_alpha_feed_news_global
from ..tools.alpha_feed_news import get_insider_transactions as get_alpha_feed_insider

logger = logging.getLogger(__name__)

# Tools organized by category
TOOLS_CATEGORIES = {
    "core_stock_apis": {
        "description": "OHLCV stock price data",
        "tools": ["get_stock_data"]
    },
    "technical_indicators": {
        "description": "Technical analysis indicators",
        "tools": ["get_indicators"]
    },
    "fundamental_data": {
        "description": "Company fundamentals",
        "tools": [
            "get_fundamentals",
            "get_balance_sheet",
            "get_cashflow",
            "get_income_statement"
        ]
    },
    "news_data": {
        "description": "News and insider data",
        "tools": [
            "get_news",
            "get_global_news",
            "get_insider_transactions",
        ]
    },
    "macro_data": {
        "description": "Macroeconomic indicators",
        "tools": ["get_macro_indicators"]
    },
    "prediction_markets": {
        "description": "Market-implied probabilities",
        "tools": ["get_prediction_markets"]
    }
}

VENDOR_LIST = [
    "alpha_feed",
    "fred",
    "polymarket",
]

OPTIONAL_CATEGORIES = {"macro_data", "prediction_markets"}

# Mapping of methods to their vendor-specific implementations
VENDOR_METHODS = {
    "get_stock_data": {
        "alpha_feed": get_alpha_feed_stock,
    },
    "get_indicators": {
        "alpha_feed": get_alpha_feed_indicator,
    },
    "get_fundamentals": {
        "alpha_feed": get_alpha_feed_fundamentals,
    },
    "get_balance_sheet": {
        "alpha_feed": get_alpha_feed_balance_sheet,
    },
    "get_cashflow": {
        "alpha_feed": get_alpha_feed_cashflow,
    },
    "get_income_statement": {
        "alpha_feed": get_alpha_feed_income_statement,
    },
    "get_news": {
        "alpha_feed": get_alpha_feed_news,
    },
    "get_global_news": {
        "alpha_feed": get_alpha_feed_news_global,
    },
    "get_insider_transactions": {
        "alpha_feed": get_alpha_feed_insider,
    },
    "get_macro_indicators": {
        "fred": get_fred_macro_data,
    },
    "get_prediction_markets": {
        "polymarket": get_polymarket_prediction_markets,
    },
}


def get_category_for_method(method: str) -> str:
    for category, info in TOOLS_CATEGORIES.items():
        if method in info["tools"]:
            return category
    raise ValueError(f"Method '{method}' not found in any category")


def get_vendor(category: str, method: str = None) -> str:
    config = get_config()
    if method:
        tool_vendors = config.get("tool_vendors", {})
        if method in tool_vendors:
            return tool_vendors[method]
    return config.get("data_vendors", {}).get(category, "default")


def route_to_vendor(method: str, *args, **kwargs):
    category = get_category_for_method(method)
    vendor_config = get_vendor(category, method)
    primary_vendors = [v.strip() for v in vendor_config.split(',')]

    if method not in VENDOR_METHODS:
        raise ValueError(f"Method '{method}' not supported")

    all_available_vendors = list(VENDOR_METHODS[method].keys())

    explicit = [v for v in primary_vendors if v and v != "default"]
    if explicit:
        vendor_chain = [v for v in explicit if v in VENDOR_METHODS[method]]
        if not vendor_chain:
            raise ValueError(
                f"Configured vendor(s) {explicit} not available for '{method}'. "
                f"Available: {all_available_vendors}."
            )
    else:
        vendor_chain = all_available_vendors

    last_no_data = None
    first_error = None
    for vendor in vendor_chain:
        vendor_impl = VENDOR_METHODS[method][vendor]
        impl_func = vendor_impl[0] if isinstance(vendor_impl, list) else vendor_impl

        try:
            return impl_func(*args, **kwargs)
        except VendorRateLimitError:
            logger.warning("Vendor %s rate-limited for %s; trying next.", vendor, method)
            continue
        except VendorNotConfiguredError as e:
            logger.warning("Vendor %s not configured for %s; trying next.", vendor, method)
            if first_error is None:
                first_error = e
            continue
        except NoMarketDataError as e:
            last_no_data = e
            continue
        except Exception as e:
            logger.warning("Vendor %s failed for %s: %s", vendor, method, e)
            if first_error is None:
                first_error = e
            continue

    if last_no_data is not None:
        sym = last_no_data.symbol
        canonical = last_no_data.canonical
        resolved = "" if canonical == sym else f" (resolved to '{canonical}')"
        reason = f" ({last_no_data.detail})" if last_no_data.detail else ""
        return (
            f"NO_DATA_AVAILABLE: No usable market data for '{sym}'{resolved} "
            f"from any configured vendor{reason}."
        )

    if first_error is not None:
        if category in OPTIONAL_CATEGORIES:
            logger.warning("Optional %s unavailable for %s: %s", category, method, first_error)
            return f"DATA_UNAVAILABLE: optional {category} could not be retrieved ({first_error})."
        raise first_error

    raise RuntimeError(f"No available vendor for '{method}'")
