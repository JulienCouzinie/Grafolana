"""Isolated profiling benchmark for the transaction parsing endpoints.

Run from the repository root with:
    GrafolanaBack\\venv\\Scripts\\python.exe GrafolanaBack\\benchmark_parser.py
"""

from __future__ import annotations

import cProfile
import hashlib
import json
import pstats
import sys
import time
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Optional
from unittest import mock

import base58
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction_status import EncodedConfirmedTransactionWithStatusMeta

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from GrafolanaBack.domain.prices.sol_price_service import SOLPriceService
from GrafolanaBack.domain.rpc import rpc_acync_transaction_fetcher
from GrafolanaBack.domain.transaction.config.dex_programs.swap_programs import SWAP_PROGRAMS
from GrafolanaBack.domain.transaction.services import transaction_parser_service
from GrafolanaBack.domain.transaction.services import transaction_service
from GrafolanaBack.domain.transaction.services.transaction_parser_service import (
    TransactionParserService,
)

BLOCK_TIME = 1_700_000_000
ACCOUNT_TRANSACTION_COUNT = 1_000
BLOCK_TRANSACTION_COUNT = 1_500
TOP_FUNCTION_COUNT = 25
BASELINE_TIMINGS_SECONDS: dict[str, Optional[float]] = {
    "get_transaction_from_signature": None,
    "get_account_graph_data (1,000 txs)": 6.948,
    "get_block_graph_data (~1,500 txs)": 9.364,
}
BASELINE_CPROFILE_TOP = {
    "Account (1,000 txs)": (
        "parse_transaction 4.947s",
        "resolve_swap 2.744s",
        "new_account_version/deepcopy 0.963s",
        "analyse_isomorphic_transactions 0.868s",
        "parse_transfer 0.833s",
    ),
    "Block (~1,500 txs)": (
        "parse_transaction 5.995s",
        "resolve_swap 3.211s",
        "analyse_isomorphic_transactions 1.572s",
        "new_account_version/deepcopy 1.220s",
        "parse_transfer 0.986s",
    ),
}
EXPECTED_ACCOUNT_GRAPH_SHA256 = (
    "0582625a821fbef369501ea22e5cd5344b83f793d8c0114f73b1596ecda68ae5"
)
EXPECTED_BLOCK_GRAPH_SHA256 = (
    "a4162406df707607a828005332d43f96a8916bee5c5a747f3b1e7b8897962e3f"
)


def _pubkey(seed: int) -> str:
    return str(Pubkey.from_bytes(bytes([seed]) * 32))


def _signature(index: int) -> str:
    value = hashlib.sha512(f"benchmark-signature-{index}".encode()).digest()
    return str(Signature.from_bytes(value))


def _account_key(address: str, signer: bool = False) -> dict[str, Any]:
    return {
        "pubkey": address,
        "signer": signer,
        "writable": True,
        "source": "transaction",
    }


def _token_balance(account_index: int, mint: str, amount: int) -> dict[str, Any]:
    return {
        "accountIndex": account_index,
        "mint": mint,
        "owner": _pubkey(1),
        "programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
        "uiTokenAmount": {
            "amount": str(amount),
            "decimals": 6,
            "uiAmount": amount / 1_000_000,
            "uiAmountString": str(amount / 1_000_000),
        },
    }


def _token_transfer(source: str, destination: str, amount: int) -> dict[str, Any]:
    return {
        "program": "spl-token",
        "programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
        "parsed": {
            "type": "transfer",
            "info": {
                "source": source,
                "destination": destination,
                "amount": str(amount),
                "authority": _pubkey(1),
            },
        },
        "stackHeight": 2,
    }


def _dex_instruction(program_address: str, accounts: list[str], terminator: int) -> dict[str, Any]:
    discriminator = hashlib.sha256(b"global:swap").digest()[:8]
    return {
        "programId": program_address,
        "accounts": accounts,
        "data": base58.b58encode(discriminator + bytes([terminator])).decode("ascii"),
        "stackHeight": 1,
    }


def make_transaction_json(index: int) -> dict[str, Any]:
    """Create one jsonParsed-style transaction with two swaps and four inner transfers."""
    wallet, user_a, pool_a, pool_b, user_b, pool_c, user_c = (
        _pubkey(seed) for seed in range(1, 8)
    )
    mint_a, mint_b, mint_c = (_pubkey(seed) for seed in range(8, 11))
    aldrin = SWAP_PROGRAMS.ALDRIN_AMM.program_address
    bonk = SWAP_PROGRAMS.BONK.program_address
    token_program = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
    system_program = "11111111111111111111111111111111"
    account_addresses = [
        wallet,
        user_a,
        pool_a,
        pool_b,
        user_b,
        pool_c,
        user_c,
        mint_a,
        mint_b,
        mint_c,
        aldrin,
        bonk,
        token_program,
        system_program,
    ]

    aldrin_accounts = [
        wallet,
        mint_a,
        mint_b,
        pool_a,
        pool_b,
        mint_c,
        user_c,
        user_b,
        user_a,
    ]
    bonk_accounts = [
        wallet,
        mint_a,
        mint_b,
        user_a,
        pool_b,
        pool_c,
        user_b,
        user_c,
    ]
    message_instructions = [
        _dex_instruction(aldrin, aldrin_accounts, 0),
        _dex_instruction(bonk, bonk_accounts, 1),
    ]
    inner_instructions = [
        {
            "index": 0,
            "instructions": [
                _token_transfer(user_a, pool_a, 1_000_000),
                _token_transfer(pool_b, user_b, 900_000),
            ],
        },
        {
            "index": 1,
            "instructions": [
                _token_transfer(user_b, pool_c, 900_000),
                _token_transfer(pool_b, user_c, 800_000),
            ],
        },
    ]
    pre_token_balances = [
        _token_balance(1, mint_a, 10_000_000),
        _token_balance(2, mint_a, 0),
        _token_balance(3, mint_b, 0),
        _token_balance(4, mint_b, 0),
        _token_balance(5, mint_b, 0),
        _token_balance(6, mint_c, 0),
    ]
    post_token_balances = [
        _token_balance(1, mint_a, 9_000_000),
        _token_balance(2, mint_a, 1_000_000),
        _token_balance(3, mint_b, 0),
        _token_balance(4, mint_b, 0),
        _token_balance(5, mint_b, 900_000),
        _token_balance(6, mint_c, 800_000),
    ]

    return {
        "slot": 250_000_000 + index,
        "transaction": {
            "signatures": [_signature(index)],
            "message": {
                "accountKeys": [
                    _account_key(address, signer=(i == 0))
                    for i, address in enumerate(account_addresses)
                ],
                "recentBlockhash": _pubkey(20),
                "instructions": message_instructions,
                "addressTableLookups": [],
            },
        },
        "meta": {
            "err": None,
            "fee": 5_000,
            "innerInstructions": inner_instructions,
            "preBalances": [1_000_000_000] * len(account_addresses),
            "postBalances": [999_995_000] * len(account_addresses),
            "preTokenBalances": pre_token_balances,
            "postTokenBalances": post_token_balances,
            "loadedAddresses": {"writable": [], "readonly": []},
            "computeUnitsConsumed": 120_000,
            "logMessages": [],
            "returnData": None,
            "status": {"Ok": None},
        },
        "blockTime": BLOCK_TIME,
        "version": "legacy",
    }


class InlineExecutor:
    """Run transaction callbacks synchronously so cProfile captures their work."""

    def submit(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> Future:
        future: Future = Future()
        try:
            future.set_result(function(*args, **kwargs))
        except BaseException as error:
            future.set_exception(error)
        return future

    def shutdown(self, wait: bool = True) -> None:
        return None


class MemoryTransactionRepository:
    def __init__(self, transaction_by_signature: dict[str, dict[str, Any]]):
        self.transaction_by_signature = transaction_by_signature

    def get_transaction(self, signature: str) -> None:
        return None

    def get_transactions_by_signatures(
        self, signatures: list[str]
    ) -> dict[str, dict[str, Any]]:
        return {
            signature: self.transaction_by_signature[signature]
            for signature in signatures
        }


def _profile(name: str, function: Callable[[], Any]) -> tuple[float, Any]:
    profiler = cProfile.Profile()
    start = time.perf_counter()
    result = profiler.runcall(function)
    elapsed = time.perf_counter() - start
    print(f"\n{name}: {elapsed:.3f}s")
    pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(
        TOP_FUNCTION_COUNT
    )
    return elapsed, result


def _output_digest(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _get_transaction_from_signature(
    parser: TransactionParserService, signature: str
) -> str:
    Signature.from_string(signature)
    return parser.getJSONTransaction(signature)


def run_benchmarks() -> None:
    fixture = make_transaction_json(0)
    transaction = EncodedConfirmedTransactionWithStatusMeta.from_json(
        json.dumps(fixture)
    )
    parser = TransactionParserService()
    parser.transaction_service._async_store_transaction = lambda *_args: None
    parser.transaction_service.transaction_repository = MemoryTransactionRepository({})

    rpc_fetcher = rpc_acync_transaction_fetcher.fetcher
    transaction_fetcher_patch = mock.patch.object(
        rpc_fetcher, "getTransaction", return_value=transaction
    )
    transaction_fetcher_patch.start()
    try:
        transaction_signature = _signature(0)
        one_tx_elapsed, tx_json = _profile(
            "get_transaction_from_signature",
            lambda: _get_transaction_from_signature(parser, transaction_signature),
        )
    finally:
        transaction_fetcher_patch.stop()

    account_signatures = [_signature(i + 1) for i in range(ACCOUNT_TRANSACTION_COUNT)]
    stored_transactions = {
        signature: make_transaction_json(i + 1)
        for i, signature in enumerate(account_signatures)
    }
    parser.transaction_service.transaction_repository = MemoryTransactionRepository(
        stored_transactions
    )
    parser.transaction_service.executor.shutdown(wait=True)
    parser.transaction_service.executor = InlineExecutor()
    signature_response = SimpleNamespace(
        value=[
            SimpleNamespace(
                signature=Signature.from_string(signature), block_time=BLOCK_TIME
            )
            for signature in account_signatures
        ]
    )

    def mocked_signatures_for_address(*_args: Any, **_kwargs: Any) -> Any:
        return signature_response

    signatures_patch = mock.patch.object(
        transaction_parser_service.client,
        "get_signatures_for_address",
        side_effect=mocked_signatures_for_address,
    )
    prices_patch = mock.patch.object(
        SOLPriceService,
        "get_sol_prices_batch",
        side_effect=lambda timestamps: {timestamp: 150.0 for timestamp in timestamps},
    )
    signatures_patch.start()
    prices_patch.start()
    try:
        account_elapsed, account_graph = _profile(
            f"get_account_graph_data ({ACCOUNT_TRANSACTION_COUNT:,} txs)",
            lambda: parser.get_account_graph_data(_pubkey(1)),
        )
    finally:
        signatures_patch.stop()
        prices_patch.stop()

    block_transactions = [
        make_transaction_json(ACCOUNT_TRANSACTION_COUNT + i + 1)
        for i in range(BLOCK_TRANSACTION_COUNT)
    ]
    block_patch = mock.patch.object(
        transaction_parser_service,
        "get_block_transactions",
        return_value={
            "result": {
                "blockTime": BLOCK_TIME,
                "transactions": block_transactions,
            }
        },
    )
    block_patch.start()
    prices_patch.start()
    try:
        block_elapsed, block_graph = _profile(
            f"get_block_graph_data (~{BLOCK_TRANSACTION_COUNT:,} txs)",
            lambda: parser.get_block_graph(300_000_000),
        )
    finally:
        block_patch.stop()
        prices_patch.stop()

    assert isinstance(tx_json, str)
    assert len(account_graph["transactions"]) == ACCOUNT_TRANSACTION_COUNT
    assert len(block_graph["transactions"]) == BLOCK_TRANSACTION_COUNT
    assert all(
        len(data["swaps"]) == 2
        for data in list(account_graph["transactions"].values())[:3]
    )
    assert all(
        len(data["swaps"]) == 2
        for data in list(block_graph["transactions"].values())[:3]
    )
    account_digest = _output_digest(account_graph)
    block_digest = _output_digest(block_graph)
    assert account_digest == EXPECTED_ACCOUNT_GRAPH_SHA256, (
        f"Account output changed: {account_digest}"
    )
    assert block_digest == EXPECTED_BLOCK_GRAPH_SHA256, (
        f"Block output changed: {block_digest}"
    )
    after_timings = {
        "get_transaction_from_signature": one_tx_elapsed,
        "get_account_graph_data (1,000 txs)": account_elapsed,
        "get_block_graph_data (~1,500 txs)": block_elapsed,
    }
    print("\nEndpoint timing comparison (single profiled run):")
    print(f"{'Flow':<48} {'Before':>10} {'After':>10} {'Change':>10}")
    for flow, after in after_timings.items():
        before = BASELINE_TIMINGS_SECONDS[flow]
        if before is None:
            before_display = "<1ms"
            change = "n/a"
        else:
            before_display = f"{before:.3f}s"
            change = f"{(before - after) / before * 100:.1f}%"
        print(f"{flow:<48} {before_display:>10} {after:>9.3f}s {change:>10}")
    print("\nBaseline cProfile hotspots:")
    for flow, functions in BASELINE_CPROFILE_TOP.items():
        print(f"{flow}: " + "; ".join(functions))
    print(f"Account graph SHA-256: {account_digest}")
    print(f"Block graph SHA-256:   {block_digest}")
    print(f"\nConfigured swap programs: {len(SWAP_PROGRAMS.get_map())}")
    parser.transaction_service.cleanup()


if __name__ == "__main__":
    run_benchmarks()
