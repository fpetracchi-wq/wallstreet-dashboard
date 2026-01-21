import httpx
import json

# Test AI chat endpoint
response = httpx.post(
    "http://localhost:8001/api/ai/chat",
    json={"message": "Cual es mi mejor posicion y deberia venderla?"},
    timeout=30.0
)

print("Status:", response.status_code)
print("\nResponse:")
print(json.dumps(response.json(), indent=2, ensure_ascii=False))
