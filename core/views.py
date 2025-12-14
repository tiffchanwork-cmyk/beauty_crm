from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.db.models import F, Sum, Count
# === 這裡新增了鎖的工具 ===
from django.contrib.admin.views.decorators import staff_member_required 
from .models import Service, Staff, Appointment, Customer, CustomerPhoto, Product, SalesOrder, SalesItem, InventoryTransaction, Commission,CustomerConsent
from datetime import datetime, timedelta, time
from decimal import Decimal
from django.contrib import messages  # <--- 新增這行

# === 1. 顯示預約時段 (公開) ===
def booking_view(request):
    services = Service.objects.all()
    staffs = Staff.objects.all()
    available_slots = []
    selected_date = request.GET.get('date')
    selected_service_id = request.GET.get('service_id')
    selected_staff_id = request.GET.get('staff_id')
    
    if selected_date and selected_service_id and selected_staff_id:
        service = get_object_or_404(Service, id=selected_service_id)
        staff = get_object_or_404(Staff, id=selected_staff_id)
        start_time = time(10, 0) 
        end_time = time(20, 0)
        query_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
        existing_appointments = Appointment.objects.filter(staff=staff, start_datetime__date=query_date).exclude(status='cancelled')
        
        current_check_time = datetime.combine(query_date, start_time)
        closing_time = datetime.combine(query_date, end_time)
        
        while current_check_time + timedelta(minutes=service.duration_minutes) <= closing_time:
            slot_start = current_check_time
            slot_end = slot_start + timedelta(minutes=service.duration_minutes)
            is_conflict = False
            for appt in existing_appointments:
                local_start = timezone.localtime(appt.start_datetime)
                local_end = timezone.localtime(appt.end_datetime)
                if slot_start < local_end.replace(tzinfo=None) and slot_end > local_start.replace(tzinfo=None):
                    is_conflict = True
                    break
            if not is_conflict:
                available_slots.append({'time': slot_start.strftime("%H:%M"), 'datetime': slot_start.strftime("%Y-%m-%d %H:%M")})
            current_check_time += timedelta(minutes=30)

    context = {'services': services, 'staffs': staffs, 'available_slots': available_slots, 'selected_date': selected_date,
               'selected_service_id': int(selected_service_id) if selected_service_id else None,
               'selected_staff_id': int(selected_staff_id) if selected_staff_id else None}
    return render(request, 'core/booking.html', context)

# === 2. 確認預約 (公開) ===
def booking_confirm_view(request):
    service_id = request.GET.get('service_id')
    staff_id = request.GET.get('staff_id')
    date_str = request.GET.get('date')
    time_str = request.GET.get('time')
    if not (service_id and staff_id and date_str and time_str): return redirect('booking')
    service = get_object_or_404(Service, id=service_id)
    staff = get_object_or_404(Staff, id=staff_id)
    
    if request.method == 'POST':
        name = request.POST.get('name')
        phone = request.POST.get('phone')
        customer, _ = Customer.objects.get_or_create(phone=phone, defaults={'name': name})
        start_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        end_datetime = start_datetime + timedelta(minutes=service.duration_minutes)
        Appointment.objects.create(customer=customer, staff=staff, service=service, start_datetime=start_datetime,
                                   end_datetime=end_datetime, status='pending', deposit_amount=service.price * Decimal('0.3'))
        return render(request, 'core/success.html', {'customer_name': name})

    return render(request, 'core/booking_confirm.html', {'service_id': service_id, 'staff_id': staff_id, 'date': date_str, 'time': time_str, 'service_name': service.name, 'staff_name': staff.name})

# === 3. 客戶列表 (建議保護，我們順便加上鎖) ===
@staff_member_required
def customer_list_view(request):
    customers = Customer.objects.all().order_by('-created_at')
    return render(request, 'core/customer_list.html', {'customers': customers})

# === 4. 客戶詳情 (升級版：加入同意書上傳) ===
@staff_member_required
def customer_detail_view(request, customer_id):
    customer = get_object_or_404(Customer, id=customer_id)
    
    if request.method == 'POST':
        # 判斷是用戶在上傳「對比照」還是「同意書」？
        
        # A. 處理對比照上傳
        if 'photo' in request.FILES:
            CustomerPhoto.objects.create(
                customer=customer, 
                photo=request.FILES['photo'], 
                tag=request.POST.get('tag')
            )
            messages.success(request, "對比照上傳成功！")
            
        # B. 處理同意書上傳 (新增的部分)
        elif 'consent_file' in request.FILES:
            CustomerConsent.objects.create(
                customer=customer,
                title=request.POST.get('consent_title'),
                file=request.FILES['consent_file']
            )
            messages.success(request, "文件/同意書存檔成功！")
            
        return redirect('customer_detail', customer_id=customer.id)
    
    # 查詢資料
    orders = SalesOrder.objects.filter(customer=customer).order_by('-created_at')
    consents = CustomerConsent.objects.filter(customer=customer).order_by('-uploaded_at') # 抓取同意書

    context = {
        'customer': customer,
        'photos': customer.photos.all().order_by('-taken_date'),
        'appointments': customer.appointment_set.all().order_by('-start_datetime'),
        'orders': orders,
        'consents': consents, # 傳給前端
    }
    return render(request, 'core/customer_detail.html', context)

# === 5. POS 收銀系統 (建議保護，順便加上鎖) ===
@staff_member_required
def pos_view(request):
    if 'cart' not in request.session:
        request.session['cart'] = []
    
    cart = request.session['cart']
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'add_item':
            item_type = request.POST.get('item_type')
            item_id = request.POST.get('item_id')
            
            if item_type == 'service':
                item = get_object_or_404(Service, id=item_id)
                cart.append({'type': 'service', 'id': item.id, 'name': item.name, 'price': float(item.price), 'qty': 1})
            elif item_type == 'product':
                item = get_object_or_404(Product, id=item_id)
                if item.current_stock > 0:
                    cart.append({'type': 'product', 'id': item.id, 'name': item.name, 'price': float(item.price), 'qty': 1})
            request.session.modified = True
            
        elif action == 'remove_item':
            index = int(request.POST.get('index'))
            if 0 <= index < len(cart):
                cart.pop(index)
                request.session.modified = True
                
        elif action == 'clear_cart':
            request.session['cart'] = []
            
# ... (前面都一樣) ...
        elif action == 'checkout':
            if not cart: return redirect('pos')
            
            # 1. 獲取表單提交的「列表」數據 (Get Lists)
            # request.POST.getlist 可以抓到同名的多個 input 值
            qtys = request.POST.getlist('qty_list')
            prices = request.POST.getlist('price_list')
            types = request.POST.getlist('item_type_list')
            ids = request.POST.getlist('item_id_list')
            discount_amount = Decimal(request.POST.get('discount_amount', '0'))
            
            staff_id = request.POST.get('staff_id')
            customer_id = request.POST.get('customer_id')
            staff = get_object_or_404(Staff, id=staff_id)
            customer = Customer.objects.get(id=customer_id) if customer_id else None
            
      # 2. 準備數據：將四個分散的 list 組合起來
            # items_data_list 每一項都會變成 (數量, 價格, 類型, ID)
            items_data_list = list(zip(qtys, prices, types, ids))

            # 3. 計算總金額 (後端重算一次最安全)
            calculated_total = Decimal('0')
            for qty, price, _, _ in items_data_list:
                calculated_total += Decimal(qty) * Decimal(price)
            
            # 扣除折扣
            final_total = calculated_total - discount_amount
            if final_total < 0: final_total = 0

            # 4. 建立訂單主體 (SalesOrder)
            order = SalesOrder.objects.create(
                customer=customer, 
                staff=staff, 
                total_amount=final_total, 
                payment_method="現金"
            )
            
            # 5. 建立訂單明細 (SalesItem) <--- 這就是讓前台能顯示「洗面乳」的關鍵！
            for qty, price, item_type, item_id in items_data_list:
                qty_val = int(qty)
                price_val = Decimal(price)
                
                if item_type == 'product':
                    product = Product.objects.get(id=item_id)
                    # 扣庫存
                    Product.objects.filter(id=item_id).update(current_stock=F('current_stock') - qty_val)
                    
                    # 儲存明細：產品
                    SalesItem.objects.create(
                        order=order, 
                        product=product,  # 這裡存入產品
                        qty=qty_val, 
                        unit_price=price_val
                    )
                    # 記錄庫存變動
                    InventoryTransaction.objects.create(product=product, change_qty=-qty_val, reason='sale', ref_order=order)
                    
                elif item_type == 'service':
                    service = Service.objects.get(id=item_id)
                    # 儲存明細：服務
                    SalesItem.objects.create(
                        order=order, 
                        service=service, # 這裡存入服務
                        qty=qty_val, 
                        unit_price=price_val
                    )

            # 6. 結尾工作
            request.session['cart'] = [] # 清空購物車
            messages.success(request, f"結帳成功！訂單編號 #{order.id}，金額 ${final_total}")
            return redirect('pos')
        
              
            # === 修改重點開始 ===
            # 1. 清空購物車
            request.session['cart'] = []
            
            # 2. 留下成功訊息 (這會暫存在瀏覽器一下下)
            messages.success(request, f"結帳成功！訂單編號 #{order.id}，金額 ${final_total}")
            
            # 3. 直接跳轉回 POS 頁面
            return redirect('pos')
            # === 修改重點結束 ===
            
        return redirect('pos')

    total_amount = sum(item['price'] * item['qty'] for item in cart)
    return render(request, 'core/pos.html', {'products': Product.objects.all(), 'services': Service.objects.all(), 'customers': Customer.objects.all(), 'staffs': Staff.objects.all(), 'cart': cart, 'total_amount': total_amount})

# === 6. 儀表板總覽 (加上鎖！) ===
@staff_member_required  # <--- 這個就是鎖
def dashboard_view(request):
    today = timezone.localtime().date()
    
    revenue_data = SalesOrder.objects.filter(created_at__date=today).aggregate(Sum('total_amount'))
    today_revenue = revenue_data['total_amount__sum'] or 0
    
    today_appt_count = Appointment.objects.filter(start_datetime__date=today).count()
    
    pending_appts = Appointment.objects.filter(status='pending').order_by('start_datetime')
    pending_count = pending_appts.count()
    
    low_stock_products = Product.objects.filter(current_stock__lte=F('reorder_threshold'))
    low_stock_count = low_stock_products.count()
    
    context = {
        'today_revenue': today_revenue,
        'today_appt_count': today_appt_count,
        'pending_appts': pending_appts,
        'pending_count': pending_count,
        'low_stock_products': low_stock_products,
        'low_stock_count': low_stock_count,
    }
    return render(request, 'core/dashboard.html', context)