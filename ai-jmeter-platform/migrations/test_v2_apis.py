#!/usr/bin/env python3
"""
Test script for V2 API endpoints
"""

import sys
import os
import requests

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_template_endpoints(base_url="http://localhost:5000"):
    """Test template management endpoints"""
    print("Testing Template Endpoints...")
    
    # Test list templates
    try:
        response = requests.get(f"{base_url}/api/script/templates")
        if response.status_code == 200:
            print("✓ GET /api/script/templates - OK")
        else:
            print(f"✗ GET /api/script/templates - Failed: {response.status_code}")
    except Exception as e:
        print(f"✗ GET /api/script/templates - Error: {e}")
    
    # Test create template (without actually creating one)
    try:
        response = requests.post(f"{base_url}/api/script/template", json={})
        # Should return 400 for missing parameters, not 500
        if response.status_code in [400, 401]:  # 400=bad request, 401=unauthorized
            print("✓ POST /api/script/template - OK (proper error handling)")
        elif response.status_code == 200:
            print("✓ POST /api/script/template - OK (created successfully)")
        else:
            print(f"✗ POST /api/script/template - Unexpected status: {response.status_code}")
    except Exception as e:
        print(f"✗ POST /api/script/template - Error: {e}")

def test_execution_endpoints(base_url="http://localhost:5000"):
    """Test execution management endpoints"""
    print("Testing Execution Endpoints...")
    
    # Test list executions
    try:
        response = requests.get(f"{base_url}/api/execute/executions")
        if response.status_code == 200:
            print("✓ GET /api/execute/executions - OK")
        else:
            print(f"✗ GET /api/execute/executions - Failed: {response.status_code}")
    except Exception as e:
        print(f"✗ GET /api/execute/executions - Error: {e}")

def main():
    """Main test function"""
    print("Testing JMeter Platform V2 APIs...\n")
    
    test_template_endpoints()
    print()
    test_execution_endpoints()
    
    print("\nAPI testing completed!")

if __name__ == "__main__":
    main()
