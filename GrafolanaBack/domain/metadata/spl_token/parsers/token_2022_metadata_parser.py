"""
Token-2022 (Token Extensions Program) metadata parser.

Handles parsing of Token-2022 mint accounts including:
- Extension detection and parsing
- MetadataPointer extension (points to where metadata is stored)
- TokenMetadata extension (embedded metadata)
"""

import struct
from typing import Optional, Dict, Any, Tuple, List
from dataclasses import dataclass
from enum import IntEnum
import base58

from GrafolanaBack.domain.logging.logging import logger


class ExtensionType(IntEnum):
    """Token-2022 extension types"""
    UNINITIALIZED = 0
    TRANSFER_FEE_CONFIG = 1
    TRANSFER_FEE_AMOUNT = 2
    MINT_CLOSE_AUTHORITY = 3
    CONFIDENTIAL_TRANSFER_MINT = 4
    CONFIDENTIAL_TRANSFER_ACCOUNT = 5
    IMMUTABLE_OWNER = 6
    MEMO_TRANSFER = 7
    NON_TRANSFERABLE = 8
    INTEREST_BEARING_CONFIG = 10
    CPI_GUARD = 11
    PERMANENT_DELEGATE = 12
    TRANSFER_HOOK = 14
    TRANSFER_HOOK_ACCOUNT = 15
    CONFIDENTIAL_TRANSFER_FEE_CONFIG = 16
    CONFIDENTIAL_TRANSFER_FEE_AMOUNT = 17
    METADATA_POINTER = 18
    TOKEN_METADATA = 19
    GROUP_POINTER = 20
    TOKEN_GROUP = 21
    GROUP_MEMBER_POINTER = 22
    TOKEN_GROUP_MEMBER = 23


@dataclass
class TokenMetadataExtension:
    """Parsed Token-2022 TokenMetadata extension"""
    update_authority: Optional[str]
    mint: str
    name: str
    symbol: str
    uri: str
    seller_fee_basis_points: int = 0
    creators: Optional[list] = None
    additional_metadata: Optional[List[Dict[str, str]]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            'update_authority': self.update_authority,
            'mint': self.mint,
            'name': self.name,
            'symbol': self.symbol,
            'uri': self.uri,
            'seller_fee_basis_points': self.seller_fee_basis_points,
            'creators': self.creators or [],
            'additional_metadata': self.additional_metadata or []
        }


@dataclass
class MetadataPointerExtension:
    """Parsed Token-2022 MetadataPointer extension"""
    authority: Optional[str]
    metadata_address: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            'authority': self.authority,
            'metadata_address': self.metadata_address
        }


class Token2022MetadataParser:
    """Parser for Token-2022 mint accounts with extensions"""
    
    # Token-2022 program ID
    TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPvmeJ"
    
    # Base Mint layout size (without extensions)
    # This is the standard mint structure before extensions data
    BASE_MINT_SIZE = 82
    ACCOUNT_TYPE_OFFSET = 165
    TLV_START_OFFSET = 166
    MINT_ACCOUNT_TYPE = 1
    
    @staticmethod
    def is_token_2022(program_id: str) -> bool:
        """Check if a program ID is Token-2022"""
        return program_id == Token2022MetadataParser.TOKEN_2022_PROGRAM_ID
    
    @staticmethod
    def has_extensions(data: bytes) -> bool:
        """Check if mint account data contains extensions"""
        return (
            len(data) > Token2022MetadataParser.TLV_START_OFFSET
            and data[Token2022MetadataParser.ACCOUNT_TYPE_OFFSET]
            == Token2022MetadataParser.MINT_ACCOUNT_TYPE
        )
    
    @staticmethod
    def get_extension_data(data: bytes) -> Optional[bytes]:
        """Extract extension data portion from mint account"""
        if not Token2022MetadataParser.has_extensions(data):
            return None
        return data[Token2022MetadataParser.TLV_START_OFFSET:]
    
    @staticmethod
    def parse_extensions(data: bytes) -> Dict[int, bytes]:
        """
        Parse Token-2022 TLV records, where each record has a u16 type,
        u16 value length, and the value bytes.
        
        Args:
            data: TLV data bytes (from TLV_START_OFFSET onward)
            
        Returns:
            Dict mapping extension type IDs to raw extension data
        """
        extensions = {}
        
        offset = 0
        while offset < len(data):
            if not any(data[offset:]):
                break
            if offset + 4 > len(data):
                logger.error("Incomplete Token-2022 extension header")
                break

            ext_type, value_length = struct.unpack_from("<HH", data, offset)
            offset += 4
            end_offset = offset + value_length
            if end_offset > len(data):
                logger.error(
                    f"Token-2022 extension {ext_type} exceeds available data"
                )
                break

            extensions[ext_type] = data[offset:end_offset]
            offset = end_offset
        
        return extensions
    
    @staticmethod
    def parse_token_metadata_extension(data: bytes, mint_address: str) -> Optional[TokenMetadataExtension]:
        """
        Parse TokenMetadata extension data.
        
        TokenMetadata stores update authority and mint pubkeys followed by
        Borsh strings for name, symbol, and URI and a vector of key/value pairs.
        
        Args:
            data: Raw TokenMetadata extension data
            mint_address: Address of the mint
            
        Returns:
            TokenMetadataExtension or None if parsing fails
        """
        if not data or len(data) < 68:
            return None
        
        try:
            offset = 0

            authority_bytes = data[offset:offset + 32]
            update_authority = (
                base58.b58encode(authority_bytes).decode('utf-8')
                if any(authority_bytes)
                else None
            )
            offset += 32
            offset += 32  # Mint pubkey; the RPC-provided mint address is canonical.

            def read_string() -> str:
                nonlocal offset
                if offset + 4 > len(data):
                    raise ValueError("Missing TokenMetadata string length")
                string_length = struct.unpack_from("<I", data, offset)[0]
                offset += 4
                end_offset = offset + string_length
                if end_offset > len(data):
                    raise ValueError("TokenMetadata string exceeds extension data")
                value = data[offset:end_offset].decode("utf-8")
                offset = end_offset
                return value

            name = read_string()
            symbol = read_string()
            uri = read_string()

            additional_metadata = []
            if offset < len(data):
                if offset + 4 > len(data):
                    return None
                pair_count = struct.unpack_from("<I", data, offset)[0]
                offset += 4
                for _ in range(pair_count):
                    additional_metadata.append({
                        "key": read_string(),
                        "value": read_string()
                    })

            return TokenMetadataExtension(
                update_authority=update_authority,
                mint=mint_address,
                name=name,
                symbol=symbol,
                uri=uri,
                additional_metadata=additional_metadata or None
            )
            
        except (struct.error, ValueError, UnicodeDecodeError) as e:
            logger.error(f"Error parsing TokenMetadata extension: {str(e)}")
            return None
    
    @staticmethod
    def parse_metadata_pointer_extension(data: bytes) -> Optional[MetadataPointerExtension]:
        """
        Parse MetadataPointer extension data.
        
        MetadataPointer contains two fixed-width pubkeys: authority and address.
        
        Args:
            data: Raw MetadataPointer extension data
            
        Returns:
            MetadataPointerExtension or None if parsing fails
        """
        if not data or len(data) < 64:
            return None
        
        try:
            authority_bytes = data[:32]
            metadata_address_bytes = data[32:64]
            authority = (
                base58.b58encode(authority_bytes).decode('utf-8')
                if any(authority_bytes)
                else None
            )
            metadata_address = base58.b58encode(
                metadata_address_bytes
            ).decode('utf-8')
            
            return MetadataPointerExtension(
                authority=authority,
                metadata_address=metadata_address
            )
            
        except (struct.error, ValueError) as e:
            logger.error(f"Error parsing MetadataPointer extension: {str(e)}")
            return None
    
    @staticmethod
    def extract_extensions_data(data: bytes, mint_address: str) -> Tuple[Optional[TokenMetadataExtension], Optional[MetadataPointerExtension], Dict[str, Any]]:
        """
        Extract and parse all relevant metadata extensions from mint account data.
        
        Args:
            data: Full mint account data (including extensions)
            mint_address: Address of the mint
            
        Returns:
            Tuple of (TokenMetadataExtension, MetadataPointerExtension, other_extensions_dict)
        """
        token_metadata = None
        metadata_pointer = None
        other_extensions = {}
        
        # Extract extension data
        ext_data = Token2022MetadataParser.get_extension_data(data)
        if not ext_data:
            return None, None, {}
        
        # Parse all extensions
        extensions = Token2022MetadataParser.parse_extensions(ext_data)
        
        # Process TokenMetadata extension
        if ExtensionType.TOKEN_METADATA in extensions:
            token_metadata = Token2022MetadataParser.parse_token_metadata_extension(
                extensions[ExtensionType.TOKEN_METADATA],
                mint_address
            )
        
        # Process MetadataPointer extension
        if ExtensionType.METADATA_POINTER in extensions:
            metadata_pointer = Token2022MetadataParser.parse_metadata_pointer_extension(
                extensions[ExtensionType.METADATA_POINTER]
            )
        
        # Store info about other extensions
        metadata_extension_types = {
            ExtensionType.TOKEN_METADATA.value,
            ExtensionType.METADATA_POINTER.value
        }
        for ext_type, ext_data_bytes in extensions.items():
            if ext_type not in metadata_extension_types:
                try:
                    extension_name = ExtensionType(ext_type).name
                except ValueError:
                    extension_name = f"UNKNOWN_{ext_type}"
                other_extensions[extension_name] = {
                    'type': ext_type,
                    'length': len(ext_data_bytes)
                }
        
        return token_metadata, metadata_pointer, other_extensions
