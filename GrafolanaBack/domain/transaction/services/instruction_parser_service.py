from collections.abc import Mapping
from typing import Dict, List, Optional, Set

from GrafolanaBack.domain.transaction.models.swap import Swap
from GrafolanaBack.domain.transaction.models.transaction_context import TransactionContext
from GrafolanaBack.domain.transaction.parsers.instruction_parsers import (
    InitializeMintParser, InitializeParser, InstructionParser, SystemTransferParser, TokenTransferParser, 
    TokenTransferCheckedParser, CreateAccountParser, CloseAccountParser,
    BurnParser, MintToParser, StakeInitializeParser, StakeWithdrawParser,
    StakeSplitParser, StakeAuthorizeParser, AssociatedTokenAccountCreateParser,
    ComputeBudgetSetComputeUnitPriceParser, SyncNativeParser, SystemAssignParser
)
from GrafolanaBack.domain.transaction.services.swap_parser_service import SwapParserService
from GrafolanaBack.domain.transaction.utils.instruction_utils import (
    Parsed_Instruction,
    decode_discriminator,
    decode_instruction_data,
)

class InstructionParserService:
    """
    Service for parsing different types of Solana instructions.
    
    This service uses the Strategy pattern to dispatch parsing to specialized
    parsers based on the instruction type.
    """
    transfer_parsers: List[InstructionParser]
    parser_by_key: Dict[str, InstructionParser]
    raw_program_addresses: Set[str]
    
    def __init__(self):
        self.transfer_parsers = [
            TokenTransferParser(),
            TokenTransferCheckedParser(),
            CreateAccountParser(),
            AssociatedTokenAccountCreateParser(),
            CloseAccountParser(),
            SystemTransferParser(),
            ComputeBudgetSetComputeUnitPriceParser(),
            BurnParser(),
            MintToParser(),
            StakeInitializeParser(),
            StakeWithdrawParser(),
            StakeSplitParser(),
            StakeAuthorizeParser(),
            SyncNativeParser(),
            SystemAssignParser(),
            InitializeMintParser(),
            InitializeParser(),
        ]
        self.parser_by_key = {}
        for parser in self.transfer_parsers:
            if not parser.instruction_keys:
                raise ValueError(
                    f"{parser.__class__.__name__} has no instruction keys"
                )
            for key in parser.instruction_keys:
                if key in self.parser_by_key:
                    raise ValueError(f"Duplicate instruction key: {key}")
                self.parser_by_key[key] = parser
        self.raw_program_addresses = {
            key.split("|", 2)[1]
            for key in self.parser_by_key
            if key.startswith("raw|")
        }

    def _get_instruction_key(
        self, instruction: Parsed_Instruction
    ) -> Optional[str]:
        if isinstance(instruction.parsed, Mapping):
            instruction_type = instruction.parsed.get("type")
            if instruction.program_name is None or instruction_type is None:
                return None

            info = instruction.parsed.get("info")
            authority_type = (
                info.get("authorityType", "")
                if isinstance(info, Mapping)
                else ""
            )
            return (
                f"parsed|{instruction.program_name}|{instruction_type}|"
                f"{authority_type}"
            )

        if instruction.program_address in self.raw_program_addresses:
            instruction_bytes = decode_instruction_data(instruction.data)
            discriminator = decode_discriminator(instruction_bytes, 1)
            return f"raw|{instruction.program_address}|{discriminator}"

        return None
    
    def parse_transfer(self, instruction: Parsed_Instruction, context: TransactionContext, parent_swap_id: int = None, parent_router_swap_id: int = None) -> bool:
        """
        Parse an instruction as a transfer, if possible.
        
        Args:
            instruction: The instruction to parse
            context: The transaction context
            graphBuilderService: Service for building the graph
            parent_swap_id: The ID of the parent swap, if applicable
            
        Returns:
            True if the instruction was parsed as a transfer, False otherwise
        """
        key = self._get_instruction_key(instruction)
        if key is None:
            return False

        parser = self.parser_by_key.get(key)
        if parser is None:
            return False

        return parser.parse(instruction, context, parent_swap_id, parent_router_swap_id)
    
    def parse_swap(self, instruction: Parsed_Instruction, context: TransactionContext, parent_router_swap_id: int = None) -> Optional[Swap]:
        return SwapParserService.parse_swap(instruction, context, parent_router_swap_id)