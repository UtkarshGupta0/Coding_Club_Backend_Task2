import requests
from flask import Flask, jsonify, request
from typing import Dict, List, Tuple
import time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

POKEAPI_BASE_URL = "https://pokeapi.co/api/v2"

def create_session_with_retries():
    session = requests.Session()
    
    retry_strategy = Retry(
        total=3,
        status_forcelist=[429, 500, 502, 503, 504],
        backoff_factor=1,
        allowed_methods=["HEAD", "GET", "OPTIONS"]
    )
    
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    return session

def build_type_chart_matrix() -> Tuple[List[List[float]], Dict[str, int], List[str]]:

    print("Building Pokémon type chart matrix... ")
    
    session = create_session_with_retries()

    try:
        all_types_url = f"{POKEAPI_BASE_URL}/type"
        print("Fetching type list...")
        response = session.get(all_types_url, params={'limit': 100}, timeout=30)
        response.raise_for_status()
        type_results = response.json()['results']
        type_names = sorted([t['name'] for t in type_results if t['name'] not in ['unknown', 'shadow']])
        
        print(f"Found {len(type_names)} types: {type_names}")
        type_to_idx = {name: i for i, name in enumerate(type_names)}
        num_types = len(type_names)

        matrix = [[1.0 for _ in range(num_types)] for _ in range(num_types)]

        for i, defending_type_name in enumerate(type_names):
            print(f"Processing type {i+1}/{len(type_names)}: {defending_type_name}")
            type_url = f"{POKEAPI_BASE_URL}/type/{defending_type_name}"
            
            try:
                response = session.get(type_url, timeout=30)
                if response.status_code != 200:
                    print(f"Warning: Could not fetch data for type '{defending_type_name}' (Status: {response.status_code})")
                    continue
                
                data = response.json()['damage_relations']
                defender_idx = type_to_idx[defending_type_name]

                for attacker in data['double_damage_from']:
                    attacker_name = attacker['name']
                    if attacker_name in type_to_idx:
                        attacker_idx = type_to_idx[attacker_name]
                        matrix[defender_idx][attacker_idx] = 2.0
                
                for attacker in data['half_damage_from']:
                    attacker_name = attacker['name']
                    if attacker_name in type_to_idx:
                        attacker_idx = type_to_idx[attacker_name]
                        matrix[defender_idx][attacker_idx] = 0.5
                    
                for attacker in data['no_damage_from']:
                    attacker_name = attacker['name']
                    if attacker_name in type_to_idx:
                        attacker_idx = type_to_idx[attacker_name]
                        matrix[defender_idx][attacker_idx] = 0.0
                        
                time.sleep(0.1)
                
            except requests.exceptions.RequestException as e:
                print(f"Error fetching data for {defending_type_name}: {e}")
                continue

        print("Type chart matrix built successfully.")
        return matrix, type_to_idx, type_names
        
    except requests.exceptions.RequestException as e:
        print(f"Failed to fetch initial type data: {e}")
        raise e
    finally:
        session.close()

app = Flask(__name__)

try:
    TYPE_MATRIX, TYPE_TO_IDX, IDX_TO_TYPE = build_type_chart_matrix()
except Exception as e:
    print(f"Error building type matrix from API: {e}")


@app.route('/', methods=['GET'])
def get_type_effectiveness():
   
    attacker = request.args.get('attacker')
    defender = request.args.get('defender')

    if attacker:
        attacker = attacker.lower().strip()
    if defender:
        defender = defender.lower().strip()

    if attacker and defender:
        if attacker not in TYPE_TO_IDX or defender not in TYPE_TO_IDX:
            return jsonify({"error": "Invalid attacker or defender type provided."}), 400
        
        attacker_idx = TYPE_TO_IDX[attacker]
        defender_idx = TYPE_TO_IDX[defender]
        multiplier = TYPE_MATRIX[defender_idx][attacker_idx]
        
        return jsonify({
            "attacker": attacker,
            "defender": defender,
            "multiplier": multiplier
        })

    elif defender:
        if defender not in TYPE_TO_IDX:
            return jsonify({"error": "Invalid defender type provided."}), 400
        
        defender_idx = TYPE_TO_IDX[defender]
        matchups = {
            attacker_name: TYPE_MATRIX[defender_idx][attacker_idx]
            for attacker_name, attacker_idx in TYPE_TO_IDX.items()
        }
        return jsonify({
            "defender": defender,
            "matchups": matchups
        })

    elif attacker:
        if attacker not in TYPE_TO_IDX:
            return jsonify({"error": "Invalid attacker type provided."}), 400
            
        attacker_idx = TYPE_TO_IDX[attacker]
        matchups = {
            defender_name: TYPE_MATRIX[defender_idx][attacker_idx]
            for defender_name, defender_idx in TYPE_TO_IDX.items()
        }
        return jsonify({
            "attacker": attacker,
            "matchups": matchups
        })
    
    else:
        return jsonify({
            "error": "Please provide 'attacker' and/or 'defender' query parameters.",
            "available_types": list(TYPE_TO_IDX.keys())
        }), 400

@app.route('/types', methods=['GET'])
def get_available_types():
    """
    API endpoint to get all available Pokemon types.
    """
    return jsonify({
        "types": sorted(list(TYPE_TO_IDX.keys())),
        "count": len(TYPE_TO_IDX)
    })

if __name__ == '__main__':
    app.run(host='localhost', port=8000, debug=True)