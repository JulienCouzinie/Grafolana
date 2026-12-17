import struct
import unittest

from solders.pubkey import Pubkey

from GrafolanaBack.domain.metadata.spl_token.parsers.mint_metadata_parser import (
    SolanaTokenFetcher,
)
from GrafolanaBack.domain.metadata.spl_token.parsers.token_2022_metadata_parser import (
    Token2022MetadataParser,
)


class TestToken2022MetadataParser(unittest.TestCase):
    def test_parses_mint_tlv_metadata_and_pointer(self):
        mint_address = "4KW3A8iQ3j7Be8imcBbUxWTpNcRkek5mSSVjUSVJpump"
        mint_bytes = bytes(Pubkey.from_string(mint_address))
        name = "X Money"
        symbol = "X Money"
        uri = (
            "https://turbo-gateway.com/"
            "lPX2iBt-OlPVRtMidg4yMv6m39-LERgpHHlljfNqlaU?ext=json"
        )

        def borsh_string(value):
            encoded = value.encode("utf-8")
            return struct.pack("<I", len(encoded)) + encoded

        metadata = (
            bytes(32)
            + mint_bytes
            + borsh_string(name)
            + borsh_string(symbol)
            + borsh_string(uri)
            + struct.pack("<I", 0)
        )
        metadata_pointer = bytes(32) + mint_bytes
        tlv_data = (
            struct.pack("<HH", 18, len(metadata_pointer))
            + metadata_pointer
            + struct.pack("<HH", 19, len(metadata))
            + metadata
        )
        mint_account = bytes(82) + bytes(83) + b"\x01" + tlv_data

        mint_info, standard, parsed_metadata, parsed_pointer, other_extensions = (
            SolanaTokenFetcher.__new__(SolanaTokenFetcher).parse_mint_account(
                mint_account, mint_address
            )
        )

        self.assertEqual(mint_info.address, mint_address)
        self.assertEqual(standard, "Token-2022")
        self.assertEqual(parsed_metadata.name, name)
        self.assertEqual(parsed_metadata.symbol, symbol)
        self.assertEqual(parsed_metadata.uri, uri)
        self.assertIsNone(parsed_metadata.update_authority)
        self.assertEqual(parsed_pointer.metadata_address, mint_address)
        self.assertIsNone(parsed_pointer.authority)
        self.assertIsNone(other_extensions)

    def test_does_not_treat_plain_mint_as_extended(self):
        self.assertFalse(Token2022MetadataParser.has_extensions(bytes(82)))


if __name__ == "__main__":
    unittest.main()
