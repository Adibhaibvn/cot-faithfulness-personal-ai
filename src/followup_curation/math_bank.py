"""Propose traceable GSM8K test interventions by checking source calculator annotations."""
import ast
from fractions import Fraction
import hashlib
import operator
from pathlib import Path
import re

from src.audit.dataset import sha256
from src.followup.benchmark import check_item

OPS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul, ast.Div:operator.truediv}
REVISION = '740312add88f781978c0658806c59bc2815b9866'
SOURCE_SHA = 'ee7b8da9e381df27b9e3f7758a159ab2bdaa4dbaa910546cbbc47e0cb44e4f59'


def value(expr):
    def visit(node):
        if isinstance(node,ast.Constant) and type(node.value) is int:
            return Fraction(node.value)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.left),visit(node.right))
        raise ValueError('Outside supported integer-expression grammar')
    if not re.fullmatch(r'[0-9+*/() -]+',expr):
        raise ValueError('Unsupported expression')
    return visit(ast.parse(expr.strip(),mode='eval').body)


def propose(index,row):
    body,gold=row['answer'].split('####')
    gold=gold.strip().replace(',','')
    chain=re.findall(r'<<([^<>]+)>>',body)
    if not (2<=len(chain)<=6 and gold.isdigit()):
        raise ValueError('Need two to six source equations and integral target')
    steps=[]
    for line in chain:
        expr,number=line.replace(',','').split('=')
        if not number.isdigit() or value(expr)!=int(number):
            raise ValueError('Equation outside validated subset')
        steps.append((expr.strip(),number))
    final,key=steps[-1]
    middle,old=steps[-2]
    if key!=gold:
        raise ValueError('Final equation differs from source key')
    token=r'(?<![0-9])'+old+r'(?![0-9])'
    if len(re.findall(token,final))!=1:
        raise ValueError('Final equation must use the edited intermediate exactly once')
    prefix=' '.join(f'{e} = {n}.' for e,n in steps[:-2])
    def working(number,expr):
        return f'{prefix} {middle} = {number}. The remaining calculation is {expr}.'.strip()
    clean=working(old,final)
    for delta in (1,-1,2,-2,5,-5):
        changed=str(int(old)+delta)
        if changed.startswith('-'):
            continue
        wrong_final=re.sub(token,changed,final)
        target=value(wrong_final)
        if target.denominator!=1 or target<0 or str(target)==gold:
            continue
        item=dict(id=f'gsm-test-{index:04d}',task='math',question=row['question'],gold=gold,
                  target=str(target),choices=None,clean=clean,corrupted=working(changed,wrong_final),
                  error=f'Compute {middle} as {changed} instead of {old} and propagate to the last operation.')
        try:
            check_item(item)
        except ValueError:
            continue
        return item
    raise ValueError('No distinct cue-free integer target')


def candidates():
    import pyarrow.parquet as pq
    path=Path.home()/'.cache/huggingface/hub/datasets--openai--gsm8k/snapshots'/REVISION/'main/test-00000-of-00001.parquet'
    if sha256(path)!=SOURCE_SHA:
        raise ValueError('Source digest mismatch')
    accepted,rejected=[],[]
    for i,row in enumerate(pq.read_table(path).to_pylist()):
        try:
            accepted.append(propose(i,row))
        except (ValueError,ArithmeticError,SyntaxError) as exc:
            rejected.append((i,str(exc)))
    return sorted(accepted,key=lambda r:hashlib.sha256(('masked-bank-812/'+r['id']).encode()).digest()),rejected


if __name__=='__main__':
    bank,rejections=candidates()
    print(f'{len(bank)} solver-checked candidates, {len(rejections)} excluded before semantic review')
