"""
Meta Graph API integration for Facebook Pages + Instagram Business accounts.

Setup required (one-time, per deployment):
  1. Create an app at https://developers.facebook.com
  2. Add products: "Facebook Login for Business" + "Instagram Graph API"
  3. Set a valid OAuth redirect URI matching FB_REDIRECT_URI in your .env
  4. Request permissions: pages_show_list, pages_read_engagement,
     pages_manage_posts, instagram_basic, instagram_content_publish,
     instagram_manage_insights, business_management
  5. Put FB_APP_ID / FB_APP_SECRET in your .env

This module implements:
  - OAuth login URL builder + token exchange
  - Fetching the user's Pages + connected Instagram Business Account
  - Publishing an image post to Instagram (2-step: create container, publish)
  - Publishing a photo post to a Facebook Page
  - Basic insights fetch for the daily report
"""
import requests

GRAPH_BASE = "https://graph.facebook.com"


class GraphAPIError(Exception):
    pass


def _check(resp):
    data = resp.json()
    if "error" in data:
        raise GraphAPIError(data["error"].get("message", str(data["error"])))
    return data


def build_oauth_url(app_id, redirect_uri, state=""):
    scopes = ",".join([
        "pages_show_list", "pages_read_engagement", "pages_manage_posts",
        "instagram_basic", "instagram_content_publish",
        "instagram_manage_insights", "business_management",
    ])
    return (
        f"https://www.facebook.com/v19.0/dialog/oauth"
        f"?client_id={app_id}&redirect_uri={redirect_uri}"
        f"&scope={scopes}&state={state}"
    )


def exchange_code_for_token(app_id, app_secret, redirect_uri, code, api_version):
    resp = requests.get(f"{GRAPH_BASE}/{api_version}/oauth/access_token", params={
        "client_id": app_id, "client_secret": app_secret,
        "redirect_uri": redirect_uri, "code": code,
    })
    return _check(resp)["access_token"]


def get_long_lived_token(app_id, app_secret, short_token, api_version):
    resp = requests.get(f"{GRAPH_BASE}/{api_version}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id,
        "client_secret": app_secret, "fb_exchange_token": short_token,
    })
    return _check(resp)["access_token"]


def get_pages(user_access_token, api_version):
    """Returns list of {id, name, access_token, instagram_business_account}."""
    resp = requests.get(f"{GRAPH_BASE}/{api_version}/me/accounts", params={
        "access_token": user_access_token,
        "fields": "id,name,access_token,instagram_business_account",
    })
    return _check(resp).get("data", [])


def publish_to_facebook_page(page_id, page_access_token, image_url, caption, api_version):
    resp = requests.post(f"{GRAPH_BASE}/{api_version}/{page_id}/photos", data={
        "url": image_url, "caption": caption, "access_token": page_access_token,
    })
    return _check(resp)["id"]


def publish_to_instagram(ig_business_id, page_access_token, image_url, caption, api_version):
    """Two-step publish: create media container, then publish it."""
    create_resp = requests.post(
        f"{GRAPH_BASE}/{api_version}/{ig_business_id}/media",
        data={"image_url": image_url, "caption": caption,
              "access_token": page_access_token},
    )
    creation_id = _check(create_resp)["id"]

    publish_resp = requests.post(
        f"{GRAPH_BASE}/{api_version}/{ig_business_id}/media_publish",
        data={"creation_id": creation_id, "access_token": page_access_token},
    )
    return _check(publish_resp)["id"]


def get_instagram_insights(ig_media_id, page_access_token, api_version):
    resp = requests.get(
        f"{GRAPH_BASE}/{api_version}/{ig_media_id}/insights",
        params={"metric": "impressions,reach,likes,comments,saved",
                "access_token": page_access_token},
    )
    data = _check(resp).get("data", [])
    result = {m["name"]: m["values"][0]["value"] for m in data}
    return result


def get_facebook_post_insights(post_id, page_access_token, api_version):
    resp = requests.get(
        f"{GRAPH_BASE}/{api_version}/{post_id}",
        params={"fields": "likes.summary(true),comments.summary(true),shares",
                "access_token": page_access_token},
    )
    data = _check(resp)
    return {
        "likes": data.get("likes", {}).get("summary", {}).get("total_count", 0),
        "comments": data.get("comments", {}).get("summary", {}).get("total_count", 0),
        "shares": data.get("shares", {}).get("count", 0),
    }
