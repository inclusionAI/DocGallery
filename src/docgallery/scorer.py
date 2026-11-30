"""One deterministic, offline scorer for every published question (dg-scorer-1.0)."""
from decimal import Decimal, InvalidOperation, localcontext
from functools import lru_cache
import json, re, unicodedata
from jsonschema import Draft202012Validator, validators

SCORER_VERSION='dg-scorer-1.0'
MAX_RESPONSE_BYTES=262144

class OutputError(ValueError):pass

def number(text):
    if len(text)>1024:raise OutputError('numeric literal exceeds 1024 characters')
    try:value=Decimal(text)
    except InvalidOperation:raise OutputError('invalid decimal')
    if not value.is_finite() or value and abs(value.adjusted())>10000:raise OutputError('non-finite or out-of-range number')
    return value

def pairs(items):
    result={}
    for k,v in items:
        if k in result:raise OutputError('duplicate JSON key: '+k)
        result[k]=v
    return result

def bad_constant(value):raise OutputError('nonstandard numeric constant: '+value)

def strict_loads(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_int=number,parse_float=number,parse_constant=bad_constant)

def numeric(value):return not isinstance(value,bool) and isinstance(value,(int,float,Decimal))
def integral(value):return numeric(value) and Decimal(str(value))==Decimal(str(value)).to_integral_value()
_checker=Draft202012Validator.TYPE_CHECKER.redefine('number',lambda _,v:numeric(v)).redefine('integer',lambda _,v:integral(v))
SchemaValidator=validators.extend(Draft202012Validator,type_checker=_checker)

@lru_cache(maxsize=256)
def validator(schema_text):
    schema=json.loads(schema_text)
    if '$ref' in schema_text:raise OutputError('external/referenced schemas are not supported by this release')
    Draft202012Validator.check_schema(schema)
    return SchemaValidator(schema)

def schema_errors(value,schema):
    check=validator(json.dumps(schema,ensure_ascii=False,sort_keys=True))
    return [e.message for e in check.iter_errors(value)]

def semantic_equal(a,b):
    if isinstance(a,bool) or isinstance(b,bool):return type(a) is type(b) and a==b
    if numeric(a) or numeric(b):return numeric(a) and numeric(b) and Decimal(str(a))==Decimal(str(b))
    if isinstance(a,str) and isinstance(b,str):return unicodedata.normalize('NFC',a)==unicodedata.normalize('NFC',b)
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(semantic_equal(x,y) for x,y in zip(a,b))
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(semantic_equal(a[k],b[k]) for k in a)
    return a is None and b is None

def pointer(path,key):return path+'/'+str(key).replace('~','~0').replace('/','~1')

def field_rule(spec,path):
    exact=spec.get(path)
    if exact is not None:return exact
    wildcard='/'.join('*' if p.isdigit() else p for p in path.split('/'))
    return spec.get(wildcard,{})

def canonical(value,field_specs=None,path=''):
    """Our specified decimal-preserving format; not RFC8785/JCS."""
    field_specs=field_specs or {}
    if isinstance(value,dict):
        if not all(isinstance(k,str) for k in value):raise OutputError('object keys must be strings')
        keys=[unicodedata.normalize('NFC',k) for k in value]
        if len(set(keys))!=len(keys):raise OutputError('object keys collide after NFC normalization')
        return '{'+','.join(json.dumps(unicodedata.normalize('NFC',k),ensure_ascii=False)+':'+canonical(value[k],field_specs,pointer(path,k)) for k in sorted(value))+'}'
    if isinstance(value,list):return '['+','.join(canonical(v,field_specs,pointer(path,i)) for i,v in enumerate(value))+']'
    if isinstance(value,str):return json.dumps(unicodedata.normalize('NFC',value),ensure_ascii=False)
    if value is None:return 'null'
    if isinstance(value,bool):return 'true' if value else 'false'
    if numeric(value):
        v=Decimal(str(value));rule=field_rule(field_specs,path);places=rule.get('decimal_places')
        if not v.is_finite():raise OutputError('non-finite number')
        if v==0:v=abs(v)
        if places is not None:
            if type(places) is not int or not 0<=places<=30:raise OutputError('invalid fixed decimal places')
            with localcontext() as ctx:
                ctx.prec=max(100,len(v.as_tuple().digits)+abs(v.as_tuple().exponent)+places+10)
                quantized=v.quantize(Decimal(1).scaleb(-places))
            if v!=quantized:raise OutputError('value has more than the declared decimal places')
            return format(quantized,f'.{places}f')
        text=format(v,'f')
        if '.' in text:text=text.rstrip('0').rstrip('.')
        return text
    raise OutputError('unsupported answer type')

def diagnostic_object(raw,schema):
    """Select only one schema-valid object, without consulting the Gold."""
    decoder=json.JSONDecoder(object_pairs_hook=pairs,parse_int=number,parse_float=number,parse_constant=bad_constant)
    candidates=[];i=0
    while i<len(raw):
        if raw[i]!='{':i+=1;continue
        try:value,n=decoder.raw_decode(raw[i:])
        except (ValueError,InvalidOperation,RecursionError):i+=1;continue
        if isinstance(value,dict) and not schema_errors(value,schema):candidates.append(value);i+=n
        else:i+=1
    return candidates[0] if len(candidates)==1 else None

def grade(raw_answer,question,gold,*,technical_failure=False):
    result={'id':question['id'],'scorer_version':SCORER_VERSION,'content_correct':None,'format_compliant':False,'strict_pass':False,'reward':0,'excluded':False,'issue_type':None,'details':[]}
    if technical_failure is True:
        return result|{'reward':None,'strict_pass':None,'excluded':True,'issue_type':'technical_failure'}
    try:
        answer=gold['answer'];schema=question['output_schema'];spec=question.get('field_specs',{})
        errors=schema_errors(answer,schema)
        if not isinstance(answer,dict) or errors:raise OutputError('Gold violates root object/schema: '+str(errors[:3]))
        expected=canonical(answer,spec)
        if gold.get('canonical_answer') is not None and expected!=gold['canonical_answer']:raise OutputError('stored canonical Gold disagrees with serializer')
    except Exception as exc:
        return result|{'reward':None,'strict_pass':None,'excluded':True,'issue_type':'invalid_reference','details':[str(exc)]}
    if not isinstance(raw_answer,str):return result|{'issue_type':'invalid_response_type'}
    try:
        if len(raw_answer.encode('utf-8'))>MAX_RESPONSE_BYTES:return result|{'issue_type':'response_too_long'}
    except UnicodeError:return result|{'issue_type':'invalid_unicode'}
    raw=raw_answer.strip(' \t\r\n')
    if not raw:return result|{'content_correct':False,'issue_type':'empty_answer'}
    try:
        parsed=strict_loads(raw)
        if not isinstance(parsed,dict):raise OutputError('outermost value must be an object')
        errors=schema_errors(parsed,schema)
        if errors:raise OutputError('; '.join(errors[:4]))
        result['content_correct']=semantic_equal(parsed,answer)
        encoded=canonical(parsed,spec)
        result['format_compliant']=raw==encoded
        result['strict_pass']=bool(result['content_correct'] and result['format_compliant'])
        result['reward']=int(result['strict_pass'])
        result['issue_type']=None if result['strict_pass'] else 'format_only' if result['content_correct'] else 'content_error'
        if not result['format_compliant']:result['details'].append('response differs from the public canonical JSON format')
    except (ValueError,InvalidOperation,UnicodeError,RecursionError) as exc:
        result['details'].append(str(exc));result['issue_type']='invalid_output'
        try:
            candidate=diagnostic_object(raw,schema)
            if candidate is not None:
                result['content_correct']=semantic_equal(candidate,answer)
                result['issue_type']='format_only' if result['content_correct'] else 'content_error'
        except (ValueError,InvalidOperation,RecursionError):pass
    return result
