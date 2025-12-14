from django.contrib import admin
from .models import (
    Customer, Staff, Service, Product, Appointment, 
    CustomerPhoto, SalesOrder, SalesItem, 
    InventoryTransaction, Commission
)

# === 1. 設定「訂單明細」的內嵌顯示 ===
class SalesItemInline(admin.TabularInline):
    model = SalesItem
    extra = 0  # 不要在下面多顯示空的欄位
    readonly_fields = ('unit_price', 'qty', 'product', 'service') # 防止隨意修改歷史訂單內容
    can_delete = False # 防止隨意刪除

# === 2. 設定「訂單主體」的顯示 ===
@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'staff', 'total_amount', 'created_at') # 列表頁顯示的欄位
    list_filter = ('created_at', 'staff') # 側邊過濾器
    search_fields = ('id', 'customer__name', 'customer__phone') # 搜尋欄
    inlines = [SalesItemInline]  # <--- 關鍵！把明細塞進去

# === 3. 其他模型的註冊 (保持原樣或簡單註冊) ===
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    # 在列表顯示 customer_code
    list_display = ('customer_code', 'name', 'phone', 'skin_type', 'created_at')
    
    # 搜尋時也可以搜編號
    search_fields = ('name', 'phone', 'customer_code')
    
    # 在編輯頁面設為唯讀 (不讓員工隨便改)
    readonly_fields = ('customer_code',)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'current_stock', 'reorder_threshold')
    list_editable = ('price', 'current_stock') # 可以在列表直接改價格和庫存

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('customer', 'service', 'staff', 'start_datetime', 'status')
    list_filter = ('status', 'start_datetime', 'staff')

# 其他簡單註冊
admin.site.register(Staff)
admin.site.register(Service)
admin.site.register(CustomerPhoto)
# admin.site.register(SalesItem) # 不用單獨註冊，因為已經內嵌在 SalesOrder 裡了
admin.site.register(InventoryTransaction)
admin.site.register(Commission)