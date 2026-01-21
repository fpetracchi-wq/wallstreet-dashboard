import httpx
import json

# Test opportunities endpoint
print("Testing opportunity detection...")
print("=" * 60)

response = httpx.get(
    "http://localhost:8001/api/opportunities",
    timeout=60.0
)

print(f"Status: {response.status_code}\n")

if response.status_code == 200:
    data = response.json()
    
    print(f"Total opportunities found: {data['total_found']}")
    print(f"MEP price: ${data['mep_price']:,.2f}")
    print(f"Timestamp: {data['timestamp']}\n")
    
    print("=" * 60)
    print("TOP 10 OPPORTUNITIES:")
    print("=" * 60)
    
    for i, opp in enumerate(data['opportunities'][:10], 1):
        print(f"\n{i}. [{opp['type'].upper()}] {opp['title']}")
        print(f"   Score: {opp.get('score', 0):.0f}/100 | Priority: {opp.get('priority', 'N/A')}")
        print(f"   {opp['description']}")
        print(f"   Action: {opp['action']}")
        if opp.get('ai_reason'):
            print(f"   AI: {opp['ai_reason']}")
        if opp.get('estimated_impact'):
            print(f"   Impact: ${opp['estimated_impact']:,.0f}")
else:
    print(f"Error: {response.text}")
