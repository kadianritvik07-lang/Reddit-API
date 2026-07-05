from fastapi import FastAPI, HTTPException, Header
import httpx
import asyncio
import os

app = FastAPI(title="Reddit Data API")

APIFY_TOKEN = os.getenv("APIFY_TOKEN")
ACTOR_ID = "practicaltools~apify-reddit-api"

async def run_apify_actor(input_data: dict):
    async with httpx.AsyncClient(timeout=120) as client:
        run_resp = await client.post(
            f"https://api.apify.com/v2/acts/{ACTOR_ID}/runs",
            params={"token": APIFY_TOKEN},
            json=input_data
        )
        run_data = run_resp.json()

        if "data" not in run_data:
            raise HTTPException(status_code=500, detail=f"Apify error: {run_data}")

        run_id = run_data["data"]["id"]

        while True:
            status_resp = await client.get(
                f"https://api.apify.com/v2/actor-runs/{run_id}",
                params={"token": APIFY_TOKEN}
            )
            status_data = status_resp.json()
            status = status_data["data"]["status"]

            if status == "SUCCEEDED":
                break
            elif status in ["FAILED", "ABORTED", "TIMED-OUT"]:
                raise HTTPException(status_code=500, detail=f"Actor run failed: {status}")

            await asyncio.sleep(2)

        dataset_id = status_data["data"]["defaultDatasetId"]
        results_resp = await client.get(
            f"https://api.apify.com/v2/datasets/{dataset_id}/items",
            params={"token": APIFY_TOKEN, "format": "json"}
        )
        return results_resp.json()


@app.get("/")
async def root():
    return {
        "status": "Reddit Data API is running",
        "endpoints": ["/subreddit/{subreddit}", "/search", "/post/comments"]
    }


@app.get("/subreddit/{subreddit}")
async def get_subreddit_posts(
    subreddit: str,
    sort: str = "hot",
    limit: int = 25,
    x_rapidapi_key: str = Header(None)
):
    """Get posts from a subreddit"""
    if limit > 100:
        limit = 100

    input_data = {
        "startUrls": [{"url": f"https://www.reddit.com/r/{subreddit}/"}],
        "sort": sort,
        "maxItems": limit,
        "skipCommunity": True
    }
    results = await run_apify_actor(input_data)
    return {"subreddit": subreddit, "posts": results, "count": len(results)}


@app.get("/search")
async def search_reddit(
    q: str,
    limit: int = 25,
    sort: str = "relevance",
    x_rapidapi_key: str = Header(None)
):
    """Search Reddit for posts by keyword"""
    if limit > 100:
        limit = 100

    input_data = {
        "searches": [q],
        "searchPosts": True,
        "sort": sort,
        "maxItems": limit
    }
    results = await run_apify_actor(input_data)
    return {"query": q, "results": results, "count": len(results)}


@app.get("/post/comments")
async def get_post_comments(
    url: str,
    limit: int = 50,
    x_rapidapi_key: str = Header(None)
):
    """Get comments from a specific Reddit post URL"""
    if limit > 200:
        limit = 200

    input_data = {
        "startUrls": [{"url": url}],
        "skipComments": False,
        "maxItems": limit
    }
    results = await run_apify_actor(input_data)
    return {"url": url, "comments": results, "count": len(results)}
