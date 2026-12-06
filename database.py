import requests
import streamlit as st
import sqlite3
from auth import settings

def request(path, payload=None, params=None):
    url,key=settings()
    token=st.session_state['auth_session']['access_token']
    headers={'apikey':key,'Authorization':'Bearer '+token}
    r=requests.request('GET' if payload is None else 'POST',url+'/rest/v1/'+path,headers=headers,json=payload,params=params,timeout=30)
    if not r.ok:
        try: msg=r.json().get('message','Ошибка базы данных')
        except ValueError: msg='Ошибка базы данных'
        if r.status_code==409: raise sqlite3.IntegrityError(msg)
        raise ValueError(msg)
    return r.json() if r.content else None

def rpc(action, **data):
    return request('rpc/logi_mutate',{'action':action,'payload':data})

def is_admin(): return bool(request('rpc/logi_is_admin',{}))
def read_rows(table, all_users=False):
    result=[]
    uid=st.session_state['auth_session']['user']['id']
    while True:
        p={'select':'*','order':'id.asc','limit':500,'offset':len(result)}
        if not all_users: p['owner_id']='eq.'+uid
        batch=request(table,params=p)
        result.extend(batch)
        if not batch: break
    return result

def get_vehicles(all_users=False): return read_rows('logi_vehicles',all_users)
def get_orders(all_users=False):
    vehicles={v['id']:v for v in get_vehicles(all_users)}
    rows=read_rows('logi_orders',all_users)
    for o in rows:
        v=vehicles.get(o['vehicle_id'],{})
        o.update(vehicle_plate=v.get('plate'),vehicle_driver=v.get('driver'))
    return rows[::-1]
def add_order(client,cargo,city_from,city_to,weight_kg,cost_kzt,due_date):
    return rpc('add_order',client=client,cargo=cargo,city_from=city_from,city_to=city_to,weight_kg=weight_kg,cost_kzt=cost_kzt,due_date=due_date)
def add_vehicle(plate,driver,vehicle_type,capacity): return rpc('add_vehicle',plate=plate,driver=driver,vehicle_type=vehicle_type,capacity=capacity)
def update_order_status(order_id,status): return rpc('status',id=int(order_id),status=status)
def delete_order(order_id): return rpc('delete_order',id=int(order_id))
def manage_vehicle(vehicle_id,action): return rpc('manage_vehicle',id=int(vehicle_id),operation=action)
def assign_vehicle(order_id): return rpc('assign',id=int(order_id))
