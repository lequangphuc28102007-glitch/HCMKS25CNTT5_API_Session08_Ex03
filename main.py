from fastapi import FastAPI, HTTPException, Query, Status, Response
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum
from datetime import date

app = FastAPI(
    title="Co-working Space Booking API",
    description="Hệ thống API quản lý vị trí bàn làm việc cố định và lịch đặt chỗ theo ngày.",
    version="1.0.0"
)


class DeskStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"

class PaymentStatus(str, Enum):
    PAID = "PAID"
    UNPAID = "UNPAID"

class DeskBase(BaseModel):
    desk_number: str = Field(..., description="Mã số bàn duy nhất (ví dụ: DSK-A-01)")
    zone: str = Field(..., min_length=2, max_length=100, description="Khu vực đặt bàn")
    price_per_day: float = Field(..., gt=0, description="Giá thuê mỗi ngày (phải lớn hơn 0)")
    status: DeskStatus = Field(..., description="Trạng thái hoạt động của bàn")

class DeskCreate(DeskBase):
    pass

class DeskResponse(DeskBase):
    id: int

class BookingCreate(BaseModel):
    desk_id: int = Field(..., description="ID của bàn làm việc muốn đặt")
    customer_name: str = Field(..., min_length=2, description="Tên khách hàng đặt chỗ")
    booking_date: date = Field(..., description="Ngày đặt chỗ (Định dạng: YYYY-MM-DD)")
    payment_status: PaymentStatus = Field(default=PaymentStatus.UNPAID, description="Trạng thái thanh toán")

class BookingResponse(BookingCreate):
    id: int


desks = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space", "price_per_day": 150000.0, "status": DeskStatus.AVAILABLE},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative", "price_per_day": 200000.0, "status": DeskStatus.AVAILABLE},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic", "price_per_day": 250000.0, "status": DeskStatus.MAINTENANCE}
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": date(2026, 7, 1),
        "payment_status": PaymentStatus.PAID
    }
]

desk_id_counter = 4
booking_id_counter = 2



@app.post("/desks", response_model=DeskResponse, status_code=Status.HTTP_201_CREATED, tags=["Desks"])
def create_desk(desk_in: DeskCreate):
    global desk_id_counter
    
    if any(d["desk_number"].strip().upper() == desk_in.desk_number.strip().upper() for d in desks):
        raise HTTPException(
            status_code=Status.HTTP_400_BAD_REQUEST,
            detail="Desk number already exists."
        )
        
    new_desk = desk_in.model_dump()
    new_desk["id"] = desk_id_counter
    desk_id_counter += 1
    
    desks.append(new_desk)
    return new_desk


@app.get("/desks", response_model=List[DeskResponse], tags=["Desks"])
def get_desks(
    zone_keyword: Optional[str] = Query(None, description="Tìm kiếm chuỗi ký tự theo trường zone"),
    max_price: Optional[float] = Query(None, gt=0, description="Lọc giá thuê mỗi ngày nhỏ hơn hoặc bằng mức giới hạn này"),
    status: Optional[DeskStatus] = Query(None, description="Lọc chính xác theo trạng thái của bàn")
):
    results = desks
    
    if zone_keyword:
        results = [d for d in results if zone_keyword.lower() in d["zone"].lower()]
        
    if max_price is not None:
        results = [d for d in results if d["price_per_day"] <= max_price]
        
    if status:
        results = [d for d in results if d["status"] == status]
        
    return results


@app.get("/desks/{desk_id}", response_model=DeskResponse, tags=["Desks"])
def get_desk_by_id(desk_id: int):
    for desk in desks:
        if desk["id"] == desk_id:
            return desk
    raise HTTPException(status_code=Status.HTTP_404_NOT_FOUND, detail="Desk not found")


@app.put("/desks/{desk_id}", response_model=DeskResponse, tags=["Desks"])
def update_desk(desk_id: int, desk_in: DeskCreate):
    for desk in desks:
        if desk["id"] == desk_id:
            if any(d["desk_number"].strip().upper() == desk_in.desk_number.strip().upper() and d["id"] != desk_id for d in desks):
                raise HTTPException(
                    status_code=Status.HTTP_400_BAD_REQUEST,
                    detail="Desk number already exists on another desk."
                )
            
            desk["desk_number"] = desk_in.desk_number
            desk["zone"] = desk_in.zone
            desk["price_per_day"] = desk_in.price_per_day
            desk["status"] = desk_in.status
            return desk
            
    raise HTTPException(status_code=Status.HTTP_404_NOT_FOUND, detail="Desk not found")


@app.delete("/desks/{desk_id}", status_code=Status.HTTP_204_NO_CONTENT, response_class=Response, tags=["Desks"])
def delete_desk(desk_id: int):
    for idx, desk in enumerate(desks):
        if desk["id"] == desk_id:
            if any(b["desk_id"] == desk_id for b in bookings):
                raise HTTPException(
                    status_code=Status.HTTP_400_BAD_REQUEST,
                    detail="Cannot delete desk because it has associated booking history."
                )
            desks.pop(idx)
            return Response(status_code=Status.HTTP_204_NO_CONTENT)
            
    raise HTTPException(status_code=Status.HTTP_404_NOT_FOUND, detail="Desk not found")



@app.get("/bookings", response_model=List[BookingResponse], tags=["Bookings"])
def get_bookings():
    return bookings


@app.post("/bookings", response_model=BookingResponse, status_code=Status.HTTP_201_CREATED, tags=["Bookings"])
def create_booking(booking_in: BookingCreate):
    global booking_id_counter
    
    target_desk = None
    for desk in desks:
        if desk["id"] == booking_in.desk_id:
            target_desk = desk
            break
            
    if not target_desk:
        raise HTTPException(status_code=Status.HTTP_404_NOT_FOUND, detail="Desk not found")
        
    if target_desk["status"] != DeskStatus.AVAILABLE:
        raise HTTPException(
            status_code=Status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot book this desk. Its current status is '{target_desk['status'].value}'."
        )
        
    for b in bookings:
        if b["desk_id"] == booking_in.desk_id and b["booking_date"] == booking_in.booking_date:
            raise HTTPException(
                status_code=Status.HTTP_400_BAD_REQUEST,
                detail=f"Overbooking Alert! This desk is already booked for date {booking_in.booking_date}."
            )
            
    new_booking = booking_in.model_dump()
    new_booking["id"] = booking_id_counter
    booking_id_counter += 1
    
    bookings.append(new_booking)
    return new_booking