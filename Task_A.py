import sys
import json
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional

POKEAPI_BASE_URL = "https://pokeapi.co/api/v2"

async def fetch_pokemon_data(session: aiohttp.ClientSession, pokemon_identifier: str) -> Optional[Dict[str, Any]]:
    pokemon_identifier = pokemon_identifier.lower().strip()
    if not pokemon_identifier:
        return None

    pokemon_url = f"{POKEAPI_BASE_URL}/pokemon/{pokemon_identifier}"
    
    try:
        async with session.get(pokemon_url) as response:
            if response.status!= 200:
                print(f"Error: Could not fetch data for '{pokemon_identifier}'. Status: {response.status}")
                return None
            pokemon_data = await response.json()

        species_url = pokemon_data.get("species", {}).get("url")
        if not species_url:
            print(f"Error: Could not find species URL for '{pokemon_identifier}'.")
            return None

        async with session.get(species_url) as response:
            if response.status!= 200:
                print(f"Error: Could not fetch species data for '{pokemon_identifier}'. Status: {response.status}")
                return None
            species_data = await response.json()

        abilities = [ability['ability']['name'] for ability in pokemon_data.get('abilities',)]
        types = [t['type']['name'] for t in pokemon_data.get('types',)]
        is_legendary = species_data.get('is_legendary', False)
        is_mythical = species_data.get('is_mythical', False)
    
        pokemon_name = pokemon_data['name']

        return {
            pokemon_name: {
                "Abilities": abilities,
                "Types": types,
                "Is Legendary": is_legendary,
                "Is Mythical": is_mythical
            }
        }

    except aiohttp.ClientError as e:
        print(f"A network error occurred for '{pokemon_identifier}': {e}")
        return None
    except json.JSONDecodeError:
        print(f"Failed to decode JSON for '{pokemon_identifier}'.")
        return None

async def main():

    if len(sys.argv) > 1:
        output_filename = sys.argv
    else:
        output_filename = "pokemon_data.json"
        print(f"Usage: python task_a.py <output_filename.json>. Defaulting to '{output_filename}'")

    try:
        with open("pokemon.txt", "r") as f:
            pokemon_list = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print("Error: 'pokemons.txt' not found. Please create this file with a list of Pokémon names or IDs.")
        return

    final_data = {}
    
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_pokemon_data(session, name) for name in pokemon_list]
        
        results = await asyncio.gather(*tasks)
        
        for result in results:
            if result:
                final_data.update(result)

    try:
        with open(str(output_filename), "w") as f:
            json.dump(final_data, f, indent=4)
        print(f"Successfully created '{output_filename}' with data for {len(final_data)} Pokémon.")
    except IOError as e:
        print(f"Error writing to file '{output_filename}': {e}")


if __name__ == "__main__":
    asyncio.run(main())