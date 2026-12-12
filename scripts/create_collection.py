import argparse
import os

from fieldservice_bot.infrai_client import InfraiClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a persistent vector collection.")
    parser.add_argument("--allow-persistent", action="store_true", help="Explicitly enable persistent collection creation")
    args = parser.parse_args()
    if not args.allow_persistent:
        parser.error("requires --allow-persistent to create a persistent collection")
    client = InfraiClient(
        api_key=os.environ["INFRAI_API_KEY"],
        base_url="https://api.infrai.cc/v1",
    )
    try:
        collection = os.environ.get("INFRAI_COLLECTION", "fieldservice-work-orders")
        dimension = int(os.environ.get("INFRAI_EMBEDDING_DIMENSION", "1536"))
        client.create_collection(collection, dimension)
        print(f"Collection ready: {collection}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
