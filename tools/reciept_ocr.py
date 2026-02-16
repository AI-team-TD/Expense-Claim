import os
from typing import Annotated
from pydantic import Field
import shutil

def upload_receipt_image(
    image_path: Annotated[str, Field(description="Path to the receipt image file")]
) -> str:
    """
    Upload and save a receipt image file.
    Returns the saved file path.
    """
    try:
        # Create receipts folder if it doesn't exist
        receipts_folder = "receipts"
        os.makedirs(receipts_folder, exist_ok=True)
        
        # Generate unique filename
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"receipt_{timestamp}.jpg"
        
        # Full path where image will be saved
        save_path = os.path.join(receipts_folder, filename)
        
        # Copy image to receipts folder
        shutil.copy(image_path, save_path)
        
        return f"Image uploaded successfully: {save_path}"
    
    except Exception as e:
        return f"Error uploading image: {str(e)}"