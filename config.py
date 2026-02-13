"""Configuration loader — reads from .env file."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    api_key: str = os.getenv("POLYMARKET_API_KEY", "")
    secret: str = os.getenv("POLYMARKET_SECRET", "")
    passphrase: str = os.getenv("POLYMARKET_PASSPHRASE", "")
    wallet_address: str = os.getenv("POLY_WALLET_ADDRESS", "")
    private_key: str = os.getenv("POLY_PRIVATE_KEY", "")

    # Safety limits
    max_bet_size: float = float(os.getenv("MAX_BET_SIZE", "50"))
    max_daily_loss: float = float(os.getenv("MAX_DAILY_LOSS", "200"))
    min_edge: float = float(os.getenv("MIN_EDGE", "0.05"))
    bankroll: float = float(os.getenv("BANKROLL", "1000"))

    # API endpoints
    gamma_api: str = "https://gamma-api.polymarket.com"
    clob_api: str = "https://clob.polymarket.com"

    def validate(self) -> bool:
        """Check that required credentials are set."""
        required = [self.api_key, self.secret, self.passphrase,
                    self.wallet_address, self.private_key]
        return all(r for r in required)


cfg = Config()
