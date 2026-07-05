import numpy as np
import cv2
from skimage.metrics import structural_similarity as ssim
import torch
import torchvision.transforms as transforms
from torchvision import models
from PIL import Image
import os
import threading

# Global model placeholder – initially None, loaded on first use
_model = None
_device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
_model_lock = threading.Lock()

def get_model():
    """Lazy load MobileNetV2 on first call."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                print("⏳ Loading AI model (first use, will be cached)...")
                model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
                model = torch.nn.Sequential(*(list(model.children())[:-1]))  # remove classification head
                model.eval()
                model.to(_device)
                _model = model
                print("✅ AI model loaded.")
    return _model

def extract_embedding(image_path):
    """Extract 1280-dim feature vector using MobileNetV2 (lazy load)."""
    try:
        model = get_model()
        preprocess = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        img = Image.open(image_path).convert('RGB')
        img_tensor = preprocess(img).unsqueeze(0).to(_device)
        with torch.no_grad():
            features = model(img_tensor)
        features = features.flatten().cpu().numpy()
        features = features / np.linalg.norm(features)
        return features.tolist()
    except Exception as e:
        print(f"Embedding error: {e}")
        return None

def cosine_similarity(emb1, emb2):
    if emb1 is None or emb2 is None:
        return 0.0
    vec1 = np.array(emb1)
    vec2 = np.array(emb2)
    dot = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    return float(dot / (norm1 * norm2)) if norm1 and norm2 else 0.0

def structural_similarity_image(img1_path, img2_path):
    try:
        img1 = cv2.imread(img1_path, cv2.IMREAD_GRAYSCALE)
        img2 = cv2.imread(img2_path, cv2.IMREAD_GRAYSCALE)
        if img1 is None or img2 is None:
            return 0.0
        img1 = cv2.resize(img1, (256, 256))
        img2 = cv2.resize(img2, (256, 256))
        score, _ = ssim(img1, img2, full=True)
        return score
    except Exception as e:
        print(f"SSIM error: {e}")
        return 0.0

def allowed_file(filename, allowed_extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions
