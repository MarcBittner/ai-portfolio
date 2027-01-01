"""The one sentence to read aloud, built from the sorting. No model writes it."""
NAMES = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "linkedin": "LinkedIn"}
GOOD_AT = {
    "total": "Right when the client bought reach and asks whether it was delivered.",
    "earned": "Right for asking what people watched without being paid to see it. It is slow to see a post that "
              "takes off after its ad began.",
    "shares": "Right for asking what people passed on or kept. A post that few saw can score high.",
}
MEASURE = {"total": "your normal total there", "earned": "your normal there", "shares": "your normal shares and saves"}


def _most_watched(posts, post):
    same = [p["shown"] or 0 for p in posts if p["network"] == post["network"]]
    return post["shown"] is not None and post["shown"] >= max(same)


def _hit(post, choice):
    free = ", with no ad" if post["bought"] == 0 else ""
    return (f"“{post['title']}” on {NAMES[post['network']]}: {post['times']:.1f} times "
            f"{MEASURE[choice]}{free}")


def headline(posts, choice):
    # Raw views are never compared across networks: "most watched" is said within one network only.
    paid = [p for p in posts if p["bought_share"] is not None and p["bought_share"] >= 0.5]
    paid.sort(key=lambda p: (_most_watched(posts, p), p["bought"]), reverse=True)
    hits = sorted((p for p in posts if p["group"] == "hit"), key=lambda p: p["times"], reverse=True)
    sentences = []
    if paid:
        p = paid[0]
        lead = f"Your most watched {NAMES[p['network']]} video" if _most_watched(posts, p) else f"“{p['title']}”"
        verdict = {"bought": "was mostly bought", "hit": "counts as a hit on this rule, but was mostly bought",
                   "normal": "was mostly bought"}.get(p["group"], "cannot be judged, and was mostly bought")
        sentences.append(f"{lead} {verdict}: {p['bought']:,} of its {p['shown']:,} views came from the ad.")
    clean = [p for p in hits if p not in paid[:1]]
    if clean:
        best = next((p for p in clean if p["bought"] == 0), clean[0])
        sentences.append(f"The strongest real hit is {_hit(best, choice)}.")
    else:
        sentences.append("No post can be called a real hit on this rule.")
    return " ".join(sentences)
