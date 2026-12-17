import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from GrafolanaBack.domain.rpc.rpc_acync_transaction_fetcher import (
    _resolve_missing_block_time,
)


class ResolveMissingBlockTimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetches_block_time_from_slot_and_rebuilds_transaction(self):
        tx_payload = object()
        transaction = SimpleNamespace(
            block_time=None,
            slot=123,
            transaction=tx_payload,
        )
        rpc_client = AsyncMock()
        rpc_client.get_block_time.return_value = SimpleNamespace(value=1_700_000_000)
        rate_limiter = AsyncMock()
        resolved_transaction = object()

        with patch(
            "GrafolanaBack.domain.rpc.rpc_acync_transaction_fetcher."
            "EncodedConfirmedTransactionWithStatusMeta",
            return_value=resolved_transaction,
        ) as transaction_type:
            result = await _resolve_missing_block_time(
                rpc_client,
                transaction,
                rate_limiter,
            )

        self.assertIs(result, resolved_transaction)
        rpc_client.get_block_time.assert_awaited_once_with(123)
        rate_limiter.acquire.assert_awaited_once_with()
        rate_limiter.record_success.assert_awaited_once_with()
        transaction_type.assert_called_once_with(123, tx_payload, 1_700_000_000)

    async def test_does_not_query_when_block_time_is_present(self):
        transaction = SimpleNamespace(block_time=1_700_000_000, slot=123)
        rpc_client = AsyncMock()
        rate_limiter = AsyncMock()

        result = await _resolve_missing_block_time(
            rpc_client,
            transaction,
            rate_limiter,
        )

        self.assertIs(result, transaction)
        rpc_client.get_block_time.assert_not_awaited()
        rate_limiter.acquire.assert_not_awaited()

    async def test_fails_when_rpc_cannot_resolve_block_time(self):
        transaction = SimpleNamespace(block_time=None, slot=123)
        rpc_client = AsyncMock()
        rpc_client.get_block_time.return_value = SimpleNamespace(value=None)

        with self.assertRaisesRegex(ValueError, "no block time.*123"):
            await _resolve_missing_block_time(
                rpc_client,
                transaction,
                AsyncMock(),
            )


if __name__ == "__main__":
    unittest.main()
