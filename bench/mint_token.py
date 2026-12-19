import argparse,base64,hashlib,hmac,json,os,time
parser=argparse.ArgumentParser()
parser.add_argument("--subject",required=True)
parser.add_argument("--tenant",required=True)
parser.add_argument("--role",action="append",required=True)
parser.add_argument("--seconds",type=int,default=300)
args=parser.parse_args()
secret=os.environ.get("GATEWAY_JWT_SECRET","")
if len(secret)<32 or not 1<=args.seconds<=3600:
    parser.error("Set a 32-character secret and use a lifetime of 1-3600 seconds")
def enc(value):
    return base64.urlsafe_b64encode(json.dumps(value,separators=(",",":")).encode()).rstrip(b"=").decode()
payload=enc({"alg":"HS256","typ":"JWT"})+"."+enc({"sub":args.subject,"tenant_id":args.tenant,
    "roles":args.role,"iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+args.seconds})
signature=base64.urlsafe_b64encode(hmac.new(secret.encode(),payload.encode(),hashlib.sha256).digest()).rstrip(b"=").decode()
print(payload+"."+signature)
