"""Report readiness without printing credentials or contacting a payment provider."""
import json
import argparse
import base64
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import os
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
python=ROOT/".venv/bin/python"
if __name__=="__main__" and python.is_file() and Path(sys.prefix).resolve()!=python.parent.parent.resolve():
    os.execv(str(python),[str(python),str(Path(__file__).resolve()),*sys.argv[1:]])
sys.path.insert(0,str(ROOT/"backend"))
import server as s

def report():
    import os
    fields=("MPESA_CONSUMER_KEY","MPESA_CONSUMER_SECRET","MPESA_PASSKEY","MPESA_SHORTCODE")
    configured={key:bool(os.getenv(key)) and "*" not in os.getenv(key,"") for key in fields}
    callback=os.getenv("MPESA_CALLBACK_URL","")
    return {
      "paymentMode":s.MODE,
      "credentialsConfigured":configured,
      "callbackConfigured":callback.startswith("https://") and "your-domain.example" not in callback and len(os.getenv("MPESA_CALLBACK_SECRET",""))>=32,
      "productionApproved":"Not verified by this command",
      "realPaymentsEnabled":s.MODE=="daraja-live",
    }
def verify_sandbox():
    key,secret=os.getenv("MPESA_CONSUMER_KEY",""),os.getenv("MPESA_CONSUMER_SECRET","")
    if not key or not secret or "*" in key+secret:
        return "Credentials not saved yet"
    authorization=base64.b64encode((key+":"+secret).encode()).decode()
    request=Request("https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials",
                    headers={"Authorization":"Basic "+authorization})
    try:
        with urlopen(request,timeout=20) as response:
            result=json.loads(response.read(64000))
        return "verified" if isinstance(result.get("access_token"),str) and result["access_token"] else "Provider did not return an access token"
    except HTTPError as error:
        code=error.code;error.close()
        return "Provider rejected authentication (HTTP "+str(code)+")"
    except (URLError,TimeoutError,ValueError):
        return "Provider could not be reached or returned an invalid response"

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sandbox",action="store_true",help="Verify sandbox OAuth only; never starts a payment.")
    args=parser.parse_args()
    result=report()
    if args.verify_sandbox:
        result["sandboxAuthentication"]=verify_sandbox()
    print(json.dumps(result,indent=2))
