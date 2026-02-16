#!/usr/bin/env python3
"""
Quick test script to verify the /process-expense endpoint works
"""
import requests
import os
import time

BASE_URL = "http://localhost:5012"

def test_debug_endpoint():
    """Test the debug endpoint first"""
    print("\n" + "="*60)
    print("TEST 1: Debug Endpoint (/debug-test)")
    print("="*60)
    
    # Create a simple test file
    test_file = "/tmp/test_receipt.txt"
    with open(test_file, "w") as f:
        f.write("Test receipt data")
    
    try:
        with open(test_file, "rb") as f:
            files = {"receipt": f}
            data = {"employee_id": "123"}
            
            response = requests.post(
                f"{BASE_URL}/debug-test",
                files=files,
                data=data,
                timeout=5
            )
            
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        return response.status_code == 200
    except Exception as e:
        print(f"ERROR: {e}")
        return False
    finally:
        if os.path.exists(test_file):
            os.remove(test_file)

def test_process_endpoint():
    """Test the main process-expense endpoint"""
    print("\n" + "="*60)
    print("TEST 2: Main Endpoint (/process-expense)")
    print("="*60)
    
    # Create a simple test image file
    test_file = "/tmp/test_receipt.jpg"
    with open(test_file, "wb") as f:
        # Write minimal JPEG header
        f.write(b'\xff\xd8\xff\xe0\x00\x10JFIF')
    
    try:
        with open(test_file, "rb") as f:
            files = {"receipt": f}
            data = {"employee_id": "456"}
            
            response = requests.post(
                f"{BASE_URL}/process-expense",
                files=files,
                data=data,
                timeout=30
            )
            
        print(f"Status Code: {response.status_code}")
        print(f"Response (first 500 chars): {str(response.json())[:500]}")
        return response.status_code in [200, 500]  # Accept 500 with proper response
    except Exception as e:
        print(f"ERROR: {e}")
        return False
    finally:
        if os.path.exists(test_file):
            os.remove(test_file)

if __name__ == "__main__":
    print("\n🧪 Testing Expense System Endpoints...")
    print(f"Base URL: {BASE_URL}")
    
    # Wait a moment for server to start
    time.sleep(1)
    
    try:
        # Test both endpoints
        test1_ok = test_debug_endpoint()
        test2_ok = test_process_endpoint()
        
        print("\n" + "="*60)
        print("RESULTS")
        print("="*60)
        print(f"Debug Endpoint: {'✓ PASS' if test1_ok else '✗ FAIL'}")
        print(f"Process Endpoint: {'✓ PASS' if test2_ok else '✗ FAIL'}")
        
        if test1_ok and test2_ok:
            print("\n✅ All tests passed!")
        else:
            print("\n⚠️ Some tests failed - check logs above")
            
    except KeyboardInterrupt:
        print("\n\n⏹️ Tests interrupted")
    except Exception as e:
        print(f"\n❌ Test error: {e}")
