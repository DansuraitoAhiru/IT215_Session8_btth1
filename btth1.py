from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field
from typing import Literal
from fastapi.responses import JSONResponse
from datetime import date, datetime

app = FastAPI()

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]

class Carriers(BaseModel):
    code: str
    name: str = Field(min_length=3)
    max_weight_capacity: int = Field(gt=0)
    status: Literal["ACTIVE", "INACTIVE", "SUSPENDED"] = "ACTIVE"

class Shipments(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(gt=0)
    dispatch_date: date
    shift: Literal["MORNING", "AFTERNOON", "NIGHT"]

def get_carrier_by_id(carrier_id: int):
    for carrier in carriers:
        if carrier["id"] == carrier_id:
            return carrier
    return None

def check_code(code: str):
    for carrier in carriers:
        if carrier["code"] == code:
            raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mã nhân viên đã tồn tại"
        )

def check_space(info: str):
    if info.strip() == "":
        raise HTTPException(
            status_code=400,
            detail="Thông tin này không được để trống"
        )
    return info

def success_response(request: Request, message: str, data=None, status_code=200):
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "message": message,
            "data": data,
            "error": None,
            "path": request.url.path
        }
    )


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status_code": exc.status_code,
            "message": "Request failed",
            "data": None,
            "error": exc.detail,
            "timestamp": datetime.now().isoformat(),
            "path": request.url.path
        }
    )


@app.post("/carriers", status_code=status.HTTP_201_CREATED)
def create_carrier(request: Request, new_carrier: Carriers):
    new_carrier.code = check_space(new_carrier.code).strip()
    check_code(new_carrier.code)
    new_carrier.name = check_space(new_carrier.name).strip()
    carriers.append({
        "id": max(carrier["id"] for carrier in carriers)+1,
        "code": new_carrier.code,
        "name": new_carrier.name,
        "max_weight_capacity": new_carrier.max_weight_capacity,
        "status": new_carrier.status
    })
    return success_response(
        request = request,
        status_code=201,
        message= "Thêm đối tác vận chuyển mới thành công",
        data=carriers
    )


@app.get("/carriers")
def get_carriers(keyword: str | None = None, status: str | None = None, min_weight: int | None = None):
    if not carriers:
        return {"message": "Danh sách người vận chuyển đang trống"}
    result = carriers
    if keyword:
        result = [carrier for carrier in result if keyword.strip().lower() in carrier['code'].strip().lower()
                  or keyword.strip().lower() in carrier['name'].strip().lower()]
    if status:
        result = [carrier for carrier in result if status.strip().upper() == carrier['status']]
    if min_weight:
        result = [carrier for carrier in result if carrier['max_weight_capacity'] >= min_weight]
    if not result:
        raise HTTPException(
            status_code=404,
            detail="Carrier not found"
        )
    return result

@app.get("/carriers/{carrier_id}")
def get_carrier(carrier_id: int):
    for carrier in carriers:
        if carrier["id"] == carrier_id:
            return carrier
    raise HTTPException(
        status_code=404,
        detail="Carrier not found"
    )

@app.put("/carriers/{carrier_id}")
def update_carrier(request: Request, carrier_id: int, new_info:Carriers):
    new_info.code = check_space(new_info.code).strip()
    check_code(new_info.code)
    new_info.name = check_space(new_info.name).strip()
    found = get_carrier_by_id(carrier_id)
    if not found:
        raise HTTPException(
        status_code=404,
        detail="Carrier not found"
    )
    found['code']= new_info.code
    found['name']= new_info.name
    found['max_weight_capacity']= new_info.max_weight_capacity
    found['status']= new_info.status
    return success_response(
        request=request,
        status_code=200,
        message="Cập nhật thành công",
        data=found
    )

@app.delete("/carriers/{carrier_id}")
def delete_carrier(request: Request, carrier_id: int):
    found = get_carrier_by_id(carrier_id)
    if not found:
        raise HTTPException(
            status_code=404,
            detail="Carrier not found"
        )
    carriers.remove(found)
    return success_response(
        request=request,
        status_code=200,
        message="Xóa thành công",
        data = found
    )


@app.post("/shipments", status_code=status.HTTP_201_CREATED)
def add_shipment(request: Request, new_ship: Shipments):
    carrier = get_carrier_by_id(new_ship.carrier_id)
    if not carrier:
        raise HTTPException(
            status_code=404,
            detail="Carrier not found"
        )
    
    if carrier['status'] != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail="Carrier is not active"
        )
    
    if new_ship.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=400,
            detail="Khối lượng chuyến hàng không được phép vượt quá năng lực vận chuyển tối đa của đối tác"
        )
    
    for shipment in shipments:
        if shipment['carrier_id'] == new_ship.carrier_id and shipment['dispatch_date'] == new_ship.dispatch_date.isoformat() and shipment['shift'] == new_ship.shift:
            raise HTTPException(
                status_code=400,
                detail="Đối tác đã có chuyến"
            )
        
    shipments.append({
        "id": max(shipment['id'] for shipment in shipments)+1,
        "carrier_id": carrier['id'],
        "order_reference": new_ship.order_reference,
        "total_weight": new_ship.total_weight,
        "dispatch_date": new_ship.dispatch_date.isoformat(),
        "shift": new_ship.shift
    })
    return success_response(
        request=request,
        status_code=201,
        message= "Thêm chuyến thành công",
        data=shipments
    )
    

@app.get("/shipments")
def get_shipments():
    if not shipments:
        return {"message": "Danh sách chuyến hiện đang trống"}
    return shipments
