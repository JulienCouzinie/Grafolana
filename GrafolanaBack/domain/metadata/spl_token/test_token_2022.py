"""
TOKEN-2022 TESTING EXAMPLES

Examples to test and verify the Token-2022 implementation.
"""

import asyncio
from GrafolanaBack.domain.metadata.spl_token.parsers.mint_metadata_parser import get_mints_info_dto, SolanaTokenFetcher


# Example 1: Fetch and display both Token and Token-2022 mints
async def test_mixed_tokens():
    """Test fetching both Token program and Token-2022 mints"""
    
    # USDC - Standard Token program mint
    usdc_address = "EPjFWaLb3odccccccccccccccccccccccccPEPPER"
    
    # Note: Add actual Token-2022 address when available
    test_addresses = [usdc_address]
    
    async with SolanaTokenFetcher(ipv4_only=True) as fetcher:
        mints = await fetcher.fetch_multiple_tokens(test_addresses)
        
        for mint in mints:
            print(f"\n{'='*60}")
            print(f"Mint Address: {mint.mint_address}")
            print(f"Token Standard: {mint.token_standard}")
            print(f"{'='*60}")
            
            # Display mint info
            if mint.mint_info:
                print(f"Decimals: {mint.mint_info.decimals}")
                print(f"Supply: {mint.mint_info.supply}")
                print(f"Is Initialized: {mint.mint_info.is_initialized}")
            
            # Display Token program metadata (Metaplex)
            if mint.token_standard == "Token" and mint.on_chain_metadata:
                meta = mint.on_chain_metadata
                print(f"\nMetaplex Metadata:")
                print(f"  Name: {meta.data.name}")
                print(f"  Symbol: {meta.data.symbol}")
                print(f"  URI: {meta.data.uri}")
                print(f"  Update Authority: {meta.update_authority}")
                if meta.data.creators:
                    print(f"  Creators: {len(meta.data.creators)}")
            
            # Display Token-2022 metadata (if present)
            if mint.token_standard == "Token-2022":
                if mint.token_2022_metadata:
                    meta = mint.token_2022_metadata
                    print(f"\nToken-2022 Metadata (TokenMetadata Extension):")
                    print(f"  Name: {meta.get('name', 'N/A')}")
                    print(f"  Symbol: {meta.get('symbol', 'N/A')}")
                    print(f"  URI: {meta.get('uri', 'N/A')}")
                    print(f"  Update Authority: {meta.get('update_authority', 'N/A')}")
                    print(f"  Seller Fee: {meta.get('seller_fee_basis_points', 0)} bps")
                    if meta.get('creators'):
                        print(f"  Creators: {len(meta['creators'])}")
                
                # Display metadata pointer if present
                if mint.token_2022_metadata_pointer:
                    ptr = mint.token_2022_metadata_pointer
                    print(f"\nToken-2022 Metadata Pointer:")
                    print(f"  Authority: {ptr.get('authority', 'N/A')}")
                    print(f"  Metadata Address: {ptr.get('metadata_address', 'N/A')}")
                
                # Display other extensions
                if mint.token_2022_extensions:
                    print(f"\nOther Token-2022 Extensions:")
                    for ext_name, ext_info in mint.token_2022_extensions.items():
                        print(f"  {ext_name}: type={ext_info.get('type')}, length={ext_info.get('length')}")


# Example 2: Compare metadata from different sources
async def test_metadata_priority():
    """Test metadata priority when multiple sources are available"""
    
    async with SolanaTokenFetcher(ipv4_only=True) as fetcher:
        # Fetch a token that might have both Token and Metaplex metadata
        mints = await fetcher.fetch_multiple_tokens(["EPjFWaLb3odccccccccccccccccccccccccPEPPER"])
        
        if not mints:
            print("No mints fetched")
            return
        
        mint = mints[0]
        
        print("\n" + "="*60)
        print("METADATA PRIORITY TEST")
        print("="*60)
        
        # Show what metadata sources are available
        print(f"\nAvailable Metadata Sources for {mint.mint_address}:")
        print(f"  ✓ Token-2022 TokenMetadata: {bool(mint.token_2022_metadata)}")
        print(f"  ✓ Token-2022 MetadataPointer: {bool(mint.token_2022_metadata_pointer)}")
        print(f"  ✓ Metaplex Metadata: {bool(mint.on_chain_metadata)}")
        print(f"  ✓ Off-chain Metadata: {bool(mint.off_chain_metadata)}")
        
        # Show which metadata is used
        print(f"\nMetadata Priority Used:")
        if mint.token_2022_metadata:
            print(f"  PRIMARY: Token-2022 TokenMetadata")
            print(f"    Name: {mint.token_2022_metadata.get('name')}")
        elif mint.on_chain_metadata:
            print(f"  PRIMARY: Metaplex Metadata")
            print(f"    Name: {mint.on_chain_metadata.data.name}")
        elif mint.off_chain_metadata:
            print(f"  PRIMARY: Off-chain Metadata")
            print(f"    Name: {mint.off_chain_metadata.name}")
        else:
            print(f"  PRIMARY: None (only mint info available)")


# Example 3: Use the DTO wrapper function
def test_dto_conversion():
    """Test the high-level DTO conversion function"""
    
    addresses = ["EPjFWaLb3odccccccccccccccccccccccccPEPPER"]
    
    # This function automatically handles Token-2022 detection and returns DTOs
    dtos = get_mints_info_dto(addresses)
    
    print("\n" + "="*60)
    print("DTO CONVERSION TEST")
    print("="*60)
    
    for dto in dtos:
        print(f"\nMint DTO for {dto.mint_address}:")
        print(f"  Standard: {dto.token_standard}")
        print(f"  Name: {dto.name}")
        print(f"  Symbol: {dto.symbol}")
        print(f"  Decimals: {dto.decimals}")
        print(f"  Is NFT: {dto.is_nft}")
        
        # Show Token-2022 specific fields if present
        if dto.token_standard == "Token-2022":
            if dto.token_2022_metadata:
                print(f"  Token-2022 Metadata: Present")
            if dto.token_2022_metadata_pointer:
                print(f"  Token-2022 Metadata Pointer: Present")
            if dto.token_2022_extensions:
                print(f"  Token-2022 Extensions: {list(dto.token_2022_extensions.keys())}")


# Example 4: Detect and handle extension types
async def test_extension_detection():
    """Test detection of various Token-2022 extensions"""
    
    async with SolanaTokenFetcher(ipv4_only=True) as fetcher:
        # This should work with any Token-2022 mint
        mints = await fetcher.fetch_multiple_tokens(["EPjFWaLb3odccccccccccccccccccccccccPEPPER"])
        
        if not mints:
            return
        
        mint = mints[0]
        
        if mint.token_standard == "Token-2022" and mint.token_2022_extensions:
            print("\n" + "="*60)
            print("EXTENSION DETECTION TEST")
            print("="*60)
            print(f"\nMint {mint.mint_address} has extensions:")
            
            for ext_name, ext_info in mint.token_2022_extensions.items():
                ext_type = ext_info.get('type')
                ext_length = ext_info.get('length')
                print(f"  {ext_name}:")
                print(f"    Type ID: {ext_type}")
                print(f"    Data Length: {ext_length} bytes")
        else:
            print("No Token-2022 extensions found in test mint")


# Example 5: Batch processing comparison
async def test_batch_performance():
    """Test batch processing of mixed token types"""
    
    import time
    
    # Create a list of test addresses (mix of Token and potential Token-2022)
    test_addresses = [
        "EPjFWaLb3odccccccccccccccccccccccccPEPPER",  # USDC
        # Add more addresses here as needed
    ]
    
    print("\n" + "="*60)
    print("BATCH PROCESSING TEST")
    print("="*60)
    
    async with SolanaTokenFetcher(ipv4_only=True) as fetcher:
        start = time.time()
        mints = await fetcher.fetch_multiple_tokens(test_addresses)
        elapsed = time.time() - start
        
        print(f"\nFetched {len(mints)} mints in {elapsed:.2f} seconds")
        print(f"Average: {elapsed/len(mints):.3f} seconds per mint")
        
        # Breakdown by standard
        token_count = sum(1 for m in mints if m.token_standard == "Token")
        token_2022_count = sum(1 for m in mints if m.token_standard == "Token-2022")
        
        print(f"\nStandard Breakdown:")
        print(f"  Token: {token_count}")
        print(f"  Token-2022: {token_2022_count}")


# Run all tests
if __name__ == "__main__":
    print("Token-2022 Implementation Tests")
    print("================================\n")
    
    # Run async tests
    asyncio.run(test_mixed_tokens())
    asyncio.run(test_metadata_priority())
    asyncio.run(test_extension_detection())
    asyncio.run(test_batch_performance())
    
    # Run sync tests
    test_dto_conversion()
    
    print("\n" + "="*60)
    print("All tests completed!")
    print("="*60)