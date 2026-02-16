import requests
import sys

def test_server():
    """Test if the OCR server is running"""
    
    # Test 1: Check if server is alive
    try:
        response = requests.get("http://127.0.0.1:8000/")
        print("✅ Server is running!")
        print(f"Response: {response.json()}")
        return True
    except requests.exceptions.ConnectionError:
        print("❌ Server is not running!")
        print("Please start the server first by running: python api_server.py")
        return False

def test_ocr(image_path):
    """Test OCR processing with an image"""
    
    if not test_server():
        return
    
    print(f"\n📄 Testing OCR with image: {image_path}")
    
    try:
        with open(image_path, 'rb') as f:
            files = {'file': (image_path, f, 'image/jpeg')}
            response = requests.post(
                "http://127.0.0.1:8000/process-document",
                files=files
            )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ OCR processing successful!")
            print(f"\nExtracted text:\n{result['data']}")
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.json())
            
    except FileNotFoundError:
        print(f"❌ Image file not found: {image_path}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # If image path provided, test OCR
        test_ocr(sys.argv[1])
    else:
        # Just test if server is running
        test_server()