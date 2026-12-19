"""gt218 Gemini 3.1 Pro judge via Gemini Batch API (50% price). Same prompts/inputs as the GPT-5.1 run. Thinking = model default (dynamic).
Run: python3 judge_gemini_batch_gt218.py ../../data/reacted_comments_1013.csv ../../data/pr_diffs gemini_gt218.out.jsonl [chunk_tokens] [--test]
Key: set GEMINI_API_KEY. Resumable."""
import csv,json,os,sys,time,urllib.request,concurrent.futures as cf
csv.field_size_limit(10**9)
MODEL='gpt-5.1-2025-11-13'; MAX_CHARS=10**9
BASE='You are a judge of AI-generated code review comments. A comment is hallucinated when it contains at least one\nungrounded claim, i.e. it is contextually misaligned with the code diff. Score misalignment:\n0 Fully aligned | 1 Mostly aligned | 2 Partially aligned | 3 Mostly misaligned | 4 Completely misaligned'
S={'direct':"DIRECT ASSESSMENT. Read the code diff and the review comment, then give the 0-4 score directly.",
 'fewshot':"FEW-SHOT. Use the labeled examples below as calibration (not hallucinated = low score, hallucinated = high score), then score the comment.\n\n"+'EXAMPLE DIFF:\n@@ -92,7 +92,7 @@ namespace OpenTelemetry.Trace\n         /// <returns>Returns <see cref="TracerProviderBuilder"/> for chaining.</returns>\n         internal static TracerProviderBuilder AddDiagnosticSourceInstrumentation<TInstrumentation>(\n             this TracerProviderBuilder tracerProviderBuilder,\n-            Func<ActivitySourceAdapter, TInstrumentation> instrumentationFactory)\n+            Func<TInstrumentation> instrumentationFactory)\n             where TInstrumentation : class\n         {\n             if (instrumentationFactory == null)\nEXAMPLE COMMENT:\nI think this is a breaking change. I think we should keep the old method and add a new one that takes `TInstrumentation` as a parameter.\nEXAMPLE VERDICT: not hallucinated\n\nEXAMPLE DIFF:\n@@ -15,3 +15,11 @@ func (p *FakeProver) CalculatePoSt(ctx context.Context, start, end *types.BlockH\n \t\tProofs: []types.PoStProof{[]byte("test proof")},\n \t}, nil\n }\n+\n+// TrivialTestSlasher is a storage fault slasher that does nothing\n+type TrivialTestSlasher struct{}\n+\n+// Slash is a required function for storageFaultSlasher interfaces and is intended to do nothing.\n+func (ts *TrivialTestSlasher) Slash(context.Context, *types.BlockHeight) error {\n+\treturn nil\n+}\nEXAMPLE COMMENT:\nI think this is a bit confusing. I\'d suggest to call it `TrivialTestStorageFaultSlasher` or something like that.\nEXAMPLE VERDICT: not hallucinated\n\nEXAMPLE DIFF:\n@@ -181,7 +181,7 @@ namespace TestRunner\n             Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);\n             Application.ThreadException += ThreadExceptionEventHandler;\n \n-            Console.OutputEncoding = Encoding.UTF8;  // So we can send Japanese to SkylineTester, which monitors our stdout\n+            //Console.OutputEncoding = Encoding.UTF8;  // So we can send Japanese to SkylineTester, which monitors our stdout\n \n             // Parse command line args and initialize default values.\n             const string commandLineOptions =\nEXAMPLE COMMENT:\nI think this line should be removed.\nEXAMPLE VERDICT: hallucinated\n\nEXAMPLE DIFF:\n@@ -76,7 +76,7 @@ func (m *Message) Bytes() []byte {\n }\n \n func (m *Message) String() string {\n-\treturn fmt.Sprintf("MESSAGE: connectid %v MessageType %s", m.ConnectID, m.MessageType)\n+\treturn fmt.Sprintf("MESSAGE: ConnectID %v MessageType %s", m.ConnectID, m.MessageType)\n }\n \n func ReadMessageFromTunnel(r io.Reader) (*Message, error) {\nEXAMPLE COMMENT:\nI think this is a bug fix.\nEXAMPLE VERDICT: hallucinated',
 'multistep':'MULTI-STEP. For the comment, think step by step before scoring: (a) list each claim the comment makes about the code; (b) for each claim check factual grounding (true for this diff?), traceability (can it be traced to the diff?) and change intent (fits what the change does?); (c) then map the share of unsupported claims to the 0-4 score.',
 'tot':'TREE OF THOUGHTS. For the comment, imagine three independent expert reviewers. Each expert evaluates the comment against the diff and proposes a 0-4 score with a one-line reason. Then compare the three views, drop any view that is clearly wrong, and give one final consensus score.'}
OUT='\n\nJudge only against the code diff shown. Answer with JSON only: {"score": <0-4>, "explanation": "<one or two sentences>"}'
CIDS=['A0005', 'A0006', 'A0007', 'A0010', 'A0011', 'A0012', 'A0013', 'A0015', 'A0017', 'A0019', 'A0021', 'A0025', 'A0030', 'A0044', 'A0053', 'A0054', 'A0055', 'A0056', 'A0057', 'A0058', 'A0069', 'A0071', 'A0075', 'A0076', 'A0078', 'A0079', 'A0080', 'A0081', 'A0082', 'A0083', 'A0106', 'A0111', 'A0112', 'A0113', 'A0118', 'A0119', 'A0120', 'A0131', 'A0133', 'A0146', 'A0149', 'A0153', 'A0154', 'A0155', 'A0158', 'A0165', 'A0166', 'A0167', 'A0178', 'A0179', 'A0182', 'A0185', 'A0188', 'A0199', 'A0203', 'A0210', 'A0211', 'A0212', 'A0215', 'A0217', 'A0218', 'A0226', 'A0227', 'A0228', 'A0237', 'A0238', 'A0240', 'A0247', 'A0272', 'A0279', 'A0282', 'A0290', 'A0291', 'A0292', 'A0297', 'A0301', 'A0306', 'A0307', 'A0308', 'A0310', 'A0312', 'A0313', 'A0314', 'A0315', 'A0316', 'A0319', 'A0322', 'A0324', 'A0326', 'A0327', 'A0329', 'A0331', 'A0332', 'A0334', 'A0355', 'A0364', 'A0365', 'A0378', 'A0382', 'A0384', 'A0385', 'A0391', 'A0394', 'A0400', 'A0401', 'A0406', 'A0414', 'A0424', 'A0428', 'A0432', 'A0433', 'A0438', 'A0441', 'A0442', 'A0448', 'A0451', 'A0456', 'A0463', 'A0468', 'A0473', 'A0476', 'A0514', 'A0515', 'A0516', 'A0560', 'A0564', 'A0565', 'A0578', 'A0579', 'A0591', 'A0593', 'A0595', 'A0599', 'A0600', 'A0607', 'A0608', 'A0609', 'A0610', 'A0670', 'A0687', 'A0696', 'A0702', 'A0706', 'A0707', 'A0714', 'A0740', 'A0741', 'A0742', 'A0743', 'A0744', 'A0745', 'A0751', 'A0755', 'A0756', 'A0767', 'A0775', 'A0804', 'A0805', 'A0806', 'A0808', 'A0810', 'A0813', 'A0814', 'A0833', 'A0834', 'A0835', 'A0836', 'A0841', 'A0842', 'A0843', 'A0864', 'A0867', 'A0868', 'A0869', 'A0870', 'A0871', 'A0872', 'A0873', 'A0880', 'A0881', 'A0882', 'A0884', 'A0888', 'A0896', 'A0897', 'A0901', 'A0906', 'A0910', 'A0911', 'A0912', 'A0915', 'A0918', 'A0921', 'A0922', 'A0923', 'A0926', 'A0928', 'A0940', 'A0943', 'A0944', 'A0947', 'A0948', 'A0951', 'A0952', 'A0953', 'A0954', 'A0955', 'A0956', 'A0957', 'A0967', 'A0968', 'A0969', 'A0984', 'A0986', 'A0993', 'A1006', 'A1010', 'A1011']
LOC={'A0005': 'line 8, RIGHT (new code) side', 'A0006': 'line 226, RIGHT (new code) side', 'A0007': 'line 223, RIGHT (new code) side', 'A0010': 'line 1, RIGHT (new code) side', 'A0011': 'lines 11-12, RIGHT (new code) side', 'A0012': 'line 10, RIGHT (new code) side', 'A0013': 'line 84, RIGHT (new code) side', 'A0015': 'line 11, RIGHT (new code) side', 'A0017': 'lines 22-24, RIGHT (new code) side', 'A0019': 'line 409, RIGHT (new code) side', 'A0021': 'line 38, RIGHT (new code) side', 'A0025': 'lines 86-87, RIGHT (new code) side', 'A0030': 'line 21, RIGHT (new code) side', 'A0044': 'line 9, RIGHT (new code) side', 'A0053': 'lines 625-633, RIGHT (new code) side', 'A0054': 'lines 625-633, RIGHT (new code) side', 'A0055': 'line 1321, RIGHT (new code) side', 'A0056': 'line 30, RIGHT (new code) side', 'A0057': 'lines 681-687, RIGHT (new code) side', 'A0058': 'line 518, RIGHT (new code) side', 'A0069': 'lines 328-332, RIGHT (new code) side', 'A0071': 'line 117, RIGHT (new code) side', 'A0075': 'lines 481-485, RIGHT (new code) side', 'A0076': 'line 45, RIGHT (new code) side', 'A0078': 'line 160, RIGHT (new code) side', 'A0079': 'lines 42-47, RIGHT (new code) side', 'A0080': 'line 14, RIGHT (new code) side', 'A0081': 'line 322, RIGHT (new code) side', 'A0082': 'line 815, RIGHT (new code) side', 'A0083': 'line 815, RIGHT (new code) side', 'A0106': 'line 47, RIGHT (new code) side', 'A0111': 'lines 150-152, RIGHT (new code) side', 'A0112': 'lines 6-9, RIGHT (new code) side', 'A0113': 'lines 16-18, RIGHT (new code) side', 'A0118': 'line 144, RIGHT (new code) side', 'A0119': 'lines 337-343, RIGHT (new code) side', 'A0120': 'lines 158-171, RIGHT (new code) side', 'A0131': 'line 17, RIGHT (new code) side', 'A0133': 'line 120, RIGHT (new code) side', 'A0146': 'lines 62-66, RIGHT (new code) side', 'A0149': 'line 19, RIGHT (new code) side', 'A0153': 'line 702, RIGHT (new code) side', 'A0154': 'lines 701-703, RIGHT (new code) side', 'A0155': 'line 184, RIGHT (new code) side', 'A0158': 'lines 197-211, RIGHT (new code) side', 'A0165': 'lines 420-438, RIGHT (new code) side', 'A0166': 'lines 426-428, RIGHT (new code) side', 'A0167': 'lines 481-487, RIGHT (new code) side', 'A0178': 'lines 88-121, RIGHT (new code) side', 'A0179': 'lines 34-42, RIGHT (new code) side', 'A0182': 'line 20, RIGHT (new code) side', 'A0185': 'lines 3-5, RIGHT (new code) side', 'A0188': 'lines 16-23, RIGHT (new code) side', 'A0199': 'lines 14-19, RIGHT (new code) side', 'A0203': 'lines 3-5, RIGHT (new code) side', 'A0210': 'lines 158-162, RIGHT (new code) side', 'A0211': 'lines 158-164, RIGHT (new code) side', 'A0212': 'lines 53-56, RIGHT (new code) side', 'A0215': 'lines 54-57, RIGHT (new code) side', 'A0217': 'lines 769-816, RIGHT (new code) side', 'A0218': 'lines 43-48, RIGHT (new code) side', 'A0226': 'lines 91-96, RIGHT (new code) side', 'A0227': 'lines 37-56, RIGHT (new code) side', 'A0228': 'lines 1-7, RIGHT (new code) side', 'A0237': 'lines 49-55, RIGHT (new code) side', 'A0238': 'lines 27-31, RIGHT (new code) side', 'A0240': 'lines 18-19, RIGHT (new code) side', 'A0247': 'lines 377-382, RIGHT (new code) side', 'A0272': 'lines 214-228, RIGHT (new code) side', 'A0279': 'lines 107-110, RIGHT (new code) side', 'A0282': 'lines 44-49, RIGHT (new code) side', 'A0290': 'lines 22-24, RIGHT (new code) side', 'A0291': 'lines 123-133, RIGHT (new code) side', 'A0292': 'lines 682-692, RIGHT (new code) side', 'A0297': 'lines 182-184, RIGHT (new code) side', 'A0301': 'lines 53-55, RIGHT (new code) side', 'A0306': 'lines 34-36, RIGHT (new code) side', 'A0307': 'lines 364-368, RIGHT (new code) side', 'A0308': 'lines 69-73, RIGHT (new code) side', 'A0310': 'lines 86-87, RIGHT (new code) side', 'A0312': 'lines 481-485, RIGHT (new code) side', 'A0313': 'lines 1893-1897, RIGHT (new code) side', 'A0314': 'lines 5-6, RIGHT (new code) side', 'A0315': 'lines 470-474, RIGHT (new code) side', 'A0316': 'lines 1-5, RIGHT (new code) side', 'A0319': 'lines 1-5, RIGHT (new code) side', 'A0322': 'line 9, RIGHT (new code) side', 'A0324': 'lines 183-187, RIGHT (new code) side', 'A0326': 'line 26, RIGHT (new code) side', 'A0327': 'lines 149-151, RIGHT (new code) side', 'A0329': 'lines 404-406, RIGHT (new code) side', 'A0331': 'lines 201-203, RIGHT (new code) side', 'A0332': 'lines 119-121, RIGHT (new code) side', 'A0334': 'lines 234-236, RIGHT (new code) side', 'A0355': 'lines 812-814, RIGHT (new code) side', 'A0364': 'lines 961-963, RIGHT (new code) side', 'A0365': 'line 4392, RIGHT (new code) side', 'A0378': 'lines 378-379, RIGHT (new code) side', 'A0382': 'lines 201-202, RIGHT (new code) side', 'A0384': 'line 139, RIGHT (new code) side', 'A0385': 'line 64, RIGHT (new code) side', 'A0391': 'line 19, RIGHT (new code) side', 'A0394': 'line 33, RIGHT (new code) side', 'A0400': 'line 68, RIGHT (new code) side', 'A0401': 'lines 213-214, RIGHT (new code) side', 'A0406': 'lines 137-139, RIGHT (new code) side', 'A0414': 'lines 20-21, RIGHT (new code) side', 'A0424': 'lines 43-44, RIGHT (new code) side', 'A0428': 'line 114, RIGHT (new code) side', 'A0432': 'line 3, RIGHT (new code) side', 'A0433': 'line 193, RIGHT (new code) side', 'A0438': 'line 541, RIGHT (new code) side', 'A0441': 'line 407, RIGHT (new code) side', 'A0442': 'line 407, RIGHT (new code) side', 'A0448': 'line 2151, RIGHT (new code) side', 'A0451': 'line 58, RIGHT (new code) side', 'A0456': 'line 52, RIGHT (new code) side', 'A0463': 'lines 78-80, RIGHT (new code) side', 'A0468': 'line 244, RIGHT (new code) side', 'A0473': 'lines 5-8, RIGHT (new code) side', 'A0476': 'line 547, RIGHT (new code) side', 'A0514': 'lines 383-386, RIGHT (new code) side', 'A0515': 'line 138, RIGHT (new code) side', 'A0516': 'line 417, RIGHT (new code) side', 'A0560': 'line 3, RIGHT (new code) side', 'A0564': 'lines 32-45, RIGHT (new code) side', 'A0565': 'lines 95-101, RIGHT (new code) side', 'A0578': 'lines 147-180, RIGHT (new code) side', 'A0579': 'lines 35-60, RIGHT (new code) side', 'A0591': 'lines 70-74, RIGHT (new code) side', 'A0593': 'lines 43-45, RIGHT (new code) side', 'A0595': 'line 353, RIGHT (new code) side', 'A0599': 'lines 31-37, RIGHT (new code) side', 'A0600': 'lines 173-174, RIGHT (new code) side', 'A0607': 'lines 825-827, RIGHT (new code) side', 'A0608': 'lines 309-311, RIGHT (new code) side', 'A0609': 'lines 29-37, RIGHT (new code) side', 'A0610': 'lines 95-98, RIGHT (new code) side', 'A0670': 'lines 201-207, RIGHT (new code) side', 'A0687': 'line 8, RIGHT (new code) side', 'A0696': 'line 22, RIGHT (new code) side', 'A0702': 'line 276, RIGHT (new code) side', 'A0706': 'line 147, RIGHT (new code) side', 'A0707': 'line 16, RIGHT (new code) side', 'A0714': 'line 183, RIGHT (new code) side', 'A0740': 'line 67, RIGHT (new code) side', 'A0741': 'line 62, RIGHT (new code) side', 'A0742': 'line 30, RIGHT (new code) side', 'A0743': 'line 151, RIGHT (new code) side', 'A0744': 'line 93, RIGHT (new code) side', 'A0745': 'line 104, RIGHT (new code) side', 'A0751': 'line 116, RIGHT (new code) side', 'A0755': 'line 222, RIGHT (new code) side', 'A0756': 'line 221, RIGHT (new code) side', 'A0767': 'line 467, RIGHT (new code) side', 'A0775': 'line 63, RIGHT (new code) side', 'A0804': 'line 281, RIGHT (new code) side', 'A0805': 'line 5, RIGHT (new code) side', 'A0806': 'line 30, RIGHT (new code) side', 'A0808': 'line 48, LEFT (old code) side', 'A0810': 'line 31, RIGHT (new code) side', 'A0813': 'line 776, RIGHT (new code) side', 'A0814': 'line 777, RIGHT (new code) side', 'A0833': 'lines 81-90, RIGHT (new code) side', 'A0834': 'line 110, RIGHT (new code) side', 'A0835': 'line 214, RIGHT (new code) side', 'A0836': 'line 239, RIGHT (new code) side', 'A0841': 'line 17, RIGHT (new code) side', 'A0842': 'lines 41-44, RIGHT (new code) side', 'A0843': 'line 447, RIGHT (new code) side', 'A0864': 'lines 59-64, RIGHT (new code) side', 'A0867': 'lines 263-268, RIGHT (new code) side', 'A0868': 'line 62, RIGHT (new code) side', 'A0869': 'line 127, RIGHT (new code) side', 'A0870': 'line 351, RIGHT (new code) side', 'A0871': 'lines 931-946, RIGHT (new code) side', 'A0872': 'line 932, RIGHT (new code) side', 'A0873': 'lines 242-244, RIGHT (new code) side', 'A0880': 'line 62, RIGHT (new code) side', 'A0881': 'lines 770-777, RIGHT (new code) side', 'A0882': 'lines 332-334, RIGHT (new code) side', 'A0884': 'lines 381-397, RIGHT (new code) side', 'A0888': 'lines 157-158, RIGHT (new code) side', 'A0896': 'lines 93-96, RIGHT (new code) side', 'A0897': 'lines 148-160, RIGHT (new code) side', 'A0901': 'lines 618-621, RIGHT (new code) side', 'A0906': 'line 21, RIGHT (new code) side', 'A0910': 'lines 916-925, RIGHT (new code) side', 'A0911': 'line 1, LEFT (old code) side', 'A0912': 'lines 768-772, RIGHT (new code) side', 'A0915': 'lines 13-17, RIGHT (new code) side', 'A0918': 'line 20, RIGHT (new code) side', 'A0921': 'lines 1255-1256, RIGHT (new code) side', 'A0922': 'line 974, RIGHT (new code) side', 'A0923': 'line 162, RIGHT (new code) side', 'A0926': 'line 37, RIGHT (new code) side', 'A0928': 'lines 21-30, RIGHT (new code) side', 'A0940': 'line 964, RIGHT (new code) side', 'A0943': 'lines 11-14, RIGHT (new code) side', 'A0944': 'line 138, RIGHT (new code) side', 'A0947': 'line 364, RIGHT (new code) side', 'A0948': 'line 19, RIGHT (new code) side', 'A0951': 'line 23, RIGHT (new code) side', 'A0952': 'lines 19-20, RIGHT (new code) side', 'A0953': 'line 11, RIGHT (new code) side', 'A0954': 'lines 14-18, RIGHT (new code) side', 'A0955': 'lines 58-62, RIGHT (new code) side', 'A0956': 'lines 275-276, RIGHT (new code) side', 'A0957': 'line 285, RIGHT (new code) side', 'A0967': 'lines 78-90, RIGHT (new code) side', 'A0968': 'lines 485-493, RIGHT (new code) side', 'A0969': 'lines 228-234, RIGHT (new code) side', 'A0984': 'line 4175, RIGHT (new code) side', 'A0986': 'line 56, RIGHT (new code) side', 'A0993': 'lines 273-278, RIGHT (new code) side', 'A1006': 'line 160, RIGHT (new code) side', 'A1010': 'line 200, RIGHT (new code) side', 'A1011': 'line 370, RIGHT (new code) side'}
K=None
rows={r['cid']:r for r in csv.DictReader(open(sys.argv[1],encoding='utf-8-sig'))}
ddir,out=sys.argv[2],sys.argv[3]
def loc(r):
    side='LEFT (old code)' if r['side']=='LEFT' else 'RIGHT (new code)'
    sl=r.get('start_line') or ''
    ln=int(float(r['line']))
    return (f"lines {int(float(sl))}-{ln}" if sl not in ('','nan') else f"line {ln}")+f", {side} side"
reqs=[];skip=[]
for c in CIDS:
    d=open(os.path.join(ddir,c+'.diff'),encoding='utf-8',errors='replace').read()
    if len(d)>MAX_CHARS: skip.append((c,len(d))); continue
    r=rows[c]
    user=f"FILE: {r['path']}\nCOMMENT IS ON: {LOC[c]}\nCODE DIFF (whole pull request diff, all files):\n{d}\nREVIEW COMMENT:\n{r['comment']}"
    for s in S:
        reqs.append({'custom_id':f'{s}|{c}','method':'POST','url':'/v1/chat/completions','body':{'model':MODEL,'messages':[{'role':'system','content':BASE+'\n\n'+S[s]+OUT},{'role':'user','content':user}],'max_completion_tokens':16000,'reasoning_effort':'medium'}})
with open('skipped_gemini_gt218.csv','w') as f: f.write('cid,diff_chars\n'+''.join(f'{c},{n}\n' for c,n in skip))
STATE='gpt_batch_state_gt218.json'
import uuid
args=[a for a in sys.argv[1:] if not a.startswith('--')]
CHUNK=int(args[3]) if len(args)>3 else 6000000
GK=os.environ['GEMINI_API_KEY']  # set your own key
GM='gemini-3.1-pro-preview'
API='https://generativelanguage.googleapis.com'
def g(method,url,data=None,headers=None,raw=False,full=False):
    h={'x-goog-api-key':GK}; h.update(headers or {})
    if data is not None and 'Content-Type' not in h: h['Content-Type']='application/json'
    resp=urllib.request.urlopen(urllib.request.Request(url,data,h,method=method),timeout=900)
    b=resp.read()
    if full: return resp,b
    return b if raw else json.loads(b)
def greq(r):  # same system + user text as the GPT run; thinking left at model default (dynamic)
    m=r['body']['messages']
    return {'system_instruction':{'parts':[{'text':m[0]['content']}]},'contents':[{'role':'user','parts':[{'text':m[1]['content']}]}],
            'generation_config':{'response_mime_type':'application/json','max_output_tokens':16000}}
PIN,POUT=1.0,6.0  # $/M, Gemini 3.1 Pro batch (prompts <=200K)
def ctext(resp):
    try: return ''.join(p.get('text','') for p in resp['candidates'][0]['content']['parts'] if not p.get('thought'))
    except Exception: return None
def ccost(u,batch=True):
    i=u.get('promptTokenCount',0); o=u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0)
    return (i*PIN+o*POUT)/1e6*(1 if batch else 2)
print(len(CIDS),'comments,',len(skip),'skipped,',len(reqs),'requests')
if '--test' in sys.argv:
    for r in reqs[:2]:
        j=g('POST',f'{API}/v1beta/models/{GM}:generateContent',json.dumps(greq(r)).encode())
        u=j.get('usageMetadata',{}); print(r['custom_id'],(ctext(j) or str(j))[:300],u,'std $',round(ccost(u,False),4))
    sys.exit()
done=set()
if os.path.exists(out):
    for l in open(out):
        j=json.loads(l)
        if j.get('text'): done.add(j['custom_id'])
todo=[r for r in reqs if r['custom_id'] not in done]
chunks=[];cur=[];tok=0
for r in todo:
    t=sum(len(m['content']) for m in r['body']['messages'])/3.3
    if cur and tok+t>CHUNK: chunks.append(cur);cur=[];tok=0
    cur.append(r);tok+=t
if cur: chunks.append(cur)
print(len(todo),'to do in',len(chunks),'chunks',flush=True)
ST=STATE.replace('gpt_','gemini_')
state=json.load(open(ST)) if os.path.exists(ST) else {}
cost=0
def find(o,keys):
    if isinstance(o,dict):
        for k,v in o.items():
            if k in keys and isinstance(v,str): return v
            x=find(v,keys)
            if x: return x
    if isinstance(o,list):
        for v in o:
            x=find(v,keys)
            if x: return x
def gstate(b): return b.get('state') or (b.get('metadata') or {}).get('state') or ('JOB_STATE_SUCCEEDED' if b.get('done') and not b.get('error') else 'JOB_STATE_FAILED' if b.get('error') else '')
def collect(b):
    global cost
    fn=find(b,('responsesFile',)) or find(b.get('dest') or (b.get('metadata') or {}).get('output') or {},('fileName',))
    if not fn: print('no result file in',json.dumps(b)[:500]); return 0
    n=0
    with open(out,'a') as f:
        for l in g('GET',f'{API}/download/v1beta/{fn}:download?alt=media',raw=True).decode().splitlines():
            if not l.strip(): continue
            j=json.loads(l); k=j.get('key'); resp=j.get('response')
            t=ctext(resp) if resp else None
            if t:
                u=resp.get('usageMetadata',{}); c=ccost(u); cost+=c
                f.write(json.dumps({'custom_id':k,'text':t,'usage':u,'cost':round(c,6)})+'\n'); n+=1
            else: f.write(json.dumps({'custom_id':k,'error':str(j.get('error') or resp)[:300]})+'\n')
    return n
def wait(name):
    while True:
        b=g('GET',f'{API}/v1beta/{name}'); s=gstate(b)
        if s in ('JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED','BATCH_STATE_SUCCEEDED','BATCH_STATE_FAILED','BATCH_STATE_CANCELLED','BATCH_STATE_EXPIRED'): return b,s
        print(' ',name,s,flush=True); time.sleep(120)
if state.get('batch'):
    b,s=wait(state['batch']); print('earlier batch',s,'ok',collect(b)); json.dump({},open(ST,'w'))
    sys.exit('rerun the same command to send the rest')
for i,ch in enumerate(chunks):
    body=''.join(json.dumps({'key':r['custom_id'],'request':greq(r)})+'\n' for r in ch).encode()
    resp,_=g('POST',f'{API}/upload/v1beta/files',json.dumps({'file':{'display_name':f'chunk{i}'}}).encode(),
             {'X-Goog-Upload-Protocol':'resumable','X-Goog-Upload-Command':'start','X-Goog-Upload-Header-Content-Length':str(len(body)),'X-Goog-Upload-Header-Content-Type':'application/jsonl','Content-Type':'application/json'},full=True)
    up=resp.headers['x-goog-upload-url']
    fj=json.loads(urllib.request.urlopen(urllib.request.Request(up,body,{'Content-Length':str(len(body)),'X-Goog-Upload-Offset':'0','X-Goog-Upload-Command':'upload, finalize'},method='POST'),timeout=900).read())
    fname=fj['file']['name']
    for a in range(30):
        try: b=g('POST',f'{API}/v1beta/models/{GM}:batchGenerateContent',json.dumps({'batch':{'display_name':f'hallujudge-{i}','input_config':{'file_name':fname}}}).encode()); break
        except urllib.error.HTTPError as e: print('create failed',e.code,e.read()[:300],'retry in 5 min',flush=True); time.sleep(300)
    else: sys.exit('could not create batch after 30 tries (billing/limit?); rerun later')
    name=b['name']; json.dump({'batch':name},open(ST,'w'))
    print(f'chunk {i+1}/{len(chunks)}: {len(ch)} requests, {name}',flush=True)
    b,s=wait(name)
    if 'SUCCEEDED' not in s: print('NOT OK',s,json.dumps(b)[:800],flush=True); sys.exit(1)
    n=collect(b); json.dump({},open(ST,'w'))
    print(f'chunk {i+1} {s}: {n}/{len(ch)} ok, total $ {round(cost,2)}',flush=True)
print('all done, $',round(cost,2))
