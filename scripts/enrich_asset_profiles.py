#!/usr/bin/env python3
"""Conservative enrichment of LBank contracts with sourced asset profiles."""
import csv, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

INPUT = Path("lbank-futures-export/lbank_linear_futures_inventory.json")
OUT = Path("lbank-asset-profiles")
CACHE = Path("lbank-asset-profile-cache.json")
UA = "LBank-Asset-Profile-Enrichment/1.0"

def get_json(url):
    req = urllib.request.Request(url, headers={"Accept":"application/json","User-Agent":UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def norm(v):
    return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())

def load_cache():
    try: return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}

def save_cache(cache):
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

def coingecko(base, cache):
    key = "cg:" + base
    if key in cache: return cache[key]
    result = {"provider":"CoinGecko","status":"not_found"}
    try:
        data = get_json("https://api.coingecko.com/api/v3/search?query=" + urllib.parse.quote(base))
        matches = [x for x in data.get("coins",[]) if norm(x.get("symbol")) == norm(base)]
        if len(matches) == 1:
            coin = matches[0]
            api = "https://api.coingecko.com/api/v3/coins/" + urllib.parse.quote(str(coin["id"]))
            detail = get_json(api + "?localization=false&tickers=false&market_data=false&community_data=false&developer_data=false&sparkline=false")
            desc = re.sub(r"<[^>]*>", " ", detail.get("description",{}).get("en","")).strip()
            result = {"provider":"CoinGecko","status":"matched_unique_symbol",
              "asset_name":detail.get("name") or coin.get("name"),"description":desc[:1800] or None,
              "asset_class":"Cryptocurrency","subcategory":"Crypto asset",
              "network_or_platform":detail.get("asset_platform_id"),
              "source_url":"https://www.coingecko.com/en/coins/"+str(coin["id"]),
              "api_source_url":api,"match_confidence":"high",
              "match_basis":"unique exact base-coin symbol"}
        elif len(matches)>1:
            result={"provider":"CoinGecko","status":"ambiguous_symbol",
              "candidate_names":[x.get("name") for x in matches[:10]],
              "match_confidence":"none","match_basis":"multiple exact-symbol candidates"}
    except Exception as e:
        result={"provider":"CoinGecko","status":"provider_error","error":str(e)[:250]}
    cache[key]=result; save_cache(cache); time.sleep(1.2)
    return result

def yahoo(symbol, cache):
    key="yh:"+symbol
    if key in cache: return cache[key]
    result={"provider":"Yahoo Finance","status":"not_found"}
    try:
        data=get_json("https://query1.finance.yahoo.com/v1/finance/search?q="+urllib.parse.quote(symbol)+"&quotesCount=10&newsCount=0")
        matches=[q for q in data.get("quotes",[]) if norm(q.get("symbol"))==norm(symbol)]
        if len(matches)==1:
            q=matches[0]; typ=str(q.get("quoteType") or "").upper()
            classes={"EQUITY":"Stock","ETF":"ETF","INDEX":"Index","CURRENCY":"Forex",
                     "FUTURE":"Derivative","COMMODITY":"Commodity","MUTUALFUND":"Fund"}
            result={"provider":"Yahoo Finance","status":"matched_exact_symbol",
              "asset_name":q.get("longname") or q.get("shortname"),
              "description":None,"asset_class":classes.get(typ,"Needs review"),
              "subcategory":typ or None,"country":q.get("region"),
              "exchange":q.get("exchDisp") or q.get("exchange"),
              "source_url":"https://finance.yahoo.com/quote/"+urllib.parse.quote(str(q.get("symbol"))),
              "match_confidence":"medium","match_basis":"exact symbol and provider quoteType"}
        elif len(matches)>1:
            result={"provider":"Yahoo Finance","status":"ambiguous_symbol",
              "candidate_names":[q.get("longname") or q.get("shortname") for q in matches[:10]],
              "match_confidence":"none","match_basis":"multiple exact-symbol results"}
    except Exception as e:
        result={"provider":"Yahoo Finance","status":"provider_error","error":str(e)[:250]}
    cache[key]=result; save_cache(cache); time.sleep(.35)
    return result

def main():
    if not INPUT.exists(): raise RuntimeError("Run lbank_futures_inventory.py first; inventory file missing.")
    rows=json.loads(INPUT.read_text(encoding="utf-8"))
    if not isinstance(rows,list) or not rows: raise RuntimeError("Inventory is empty or invalid.")
    OUT.mkdir(parents=True,exist_ok=True); cache=load_cache(); output=[]
    fetched=datetime.now(timezone.utc).isoformat()
    for n,row in enumerate(rows,1):
        symbol=str(row.get("symbol") or "").upper()
        base=str(row.get("base_coin") or "").upper()
        profile=coingecko(base,cache) if base else {}
        if profile.get("status")!="matched_unique_symbol":
            profile=yahoo(symbol,cache) if symbol else {}
        if profile.get("status") not in ("matched_unique_symbol","matched_exact_symbol"):
            profile={"provider":profile.get("provider"),"status":profile.get("status","unverified"),
              "asset_name":row.get("symbol_name") or base or symbol,"description":None,
              "asset_class":row.get("asset_type") if row.get("asset_type")!="Unclassified" else "Needs review",
              "subcategory":None,"country":None,"exchange":"LBank","source_url":None,
              "match_confidence":"none","match_basis":"no unique external exact-symbol match; manual review required",
              "candidate_names":profile.get("candidate_names"),"error":profile.get("error")}
        output.append({
          "symbol":symbol,"base_coin":base,"quote_coin":row.get("quote_coin"),
          "asset_name":profile.get("asset_name") or row.get("symbol_name") or base or symbol,
          "description":profile.get("description"),"asset_class":profile.get("asset_class","Needs review"),
          "subcategory":profile.get("subcategory"),"country":profile.get("country"),
          "network_or_platform":profile.get("network_or_platform"),
          "exchange":profile.get("exchange") or "LBank",
          "contract":{"status":row.get("status"),"state":row.get("state"),
            "price_precision":row.get("price_precision"),"quantity_precision":row.get("quantity_precision"),
            "min_order_qty":row.get("min_order_qty"),"max_order_qty":row.get("max_order_qty"),
            "min_order_amount":row.get("min_order_amount"),"maker_fee_rate":row.get("maker_fee_rate"),
            "taker_fee_rate":row.get("taker_fee_rate")},
          "market_data":{"last_price":row.get("last_price"),"mark_price":row.get("mark_price"),
            "index_price":row.get("index_price"),"change_24h":row.get("change_24h"),
            "volume_24h":row.get("volume_24h"),"turnover_24h":row.get("turnover_24h"),
            "funding_rate":row.get("funding_rate"),"open_interest":row.get("open_interest"),
            "ticker_timestamp_ms":row.get("ticker_timestamp_ms")},
          "enrichment_provider":profile.get("provider"),"enrichment_status":profile.get("status"),
          "match_confidence":profile.get("match_confidence"),"match_basis":profile.get("match_basis"),
          "source_url":profile.get("source_url"),"api_source_url":profile.get("api_source_url"),
          "candidate_names":profile.get("candidate_names"),"provider_error":profile.get("error"),
          "fetched_at_utc":fetched})
        if n%50==0: print(f"Processed {n}/{len(rows)}")
    output.sort(key=lambda x:(x["asset_class"],x["symbol"]))
    (OUT/"lbank_asset_profiles.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"lbank_asset_profiles_raw.json").write_text(json.dumps({"fetched_at_utc":fetched,"profiles":output,"cache":cache},ensure_ascii=False,indent=2),encoding="utf-8")
    flat=[]
    for x in output:
        y={k:v for k,v in x.items() if k not in ("contract","market_data","candidate_names")}
        y.update({"contract_"+k:v for k,v in x["contract"].items()})
        y.update({"market_"+k:v for k,v in x["market_data"].items()}); flat.append(y)
    with (OUT/"lbank_asset_profiles.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    counts={}
    for x in output: counts[x["enrichment_status"]]=counts.get(x["enrichment_status"],0)+1
    print("Profiles:",len(output)); print("Statuses:",json.dumps(counts,ensure_ascii=False))
    return 0

if __name__=="__main__":
    try: sys.exit(main())
    except Exception as exc:
        print("ERROR:",exc,file=sys.stderr); sys.exit(1)
