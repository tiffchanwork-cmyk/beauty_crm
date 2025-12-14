from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError

# 1. 客戶資料表
class Customer(models.Model):
    # === 1. 選項定義 ===
    SKIN_TYPE_CHOICES = [
        ('dry', '乾性'),
        ('oily', '油性'),
        ('combo', '混合性'),
        ('sensitive', '敏感性'),
    ]

    # === 2. 新增：自動編號欄位 ===
    customer_code = models.CharField(max_length=20, unique=True, blank=True, null=True, verbose_name="客戶編號")

    # === 3. 基本資料 (就是這裡之前不小心不見了) ===
    name = models.CharField(max_length=100, verbose_name="客戶姓名")
    phone = models.CharField(max_length=20, unique=True, verbose_name="電話")
    email = models.EmailField(blank=True, null=True, verbose_name="電子郵件")
    
    # 這裡就是報錯說找不到的 skin_type
    skin_type = models.CharField(
        max_length=20, 
        choices=SKIN_TYPE_CHOICES, 
        default='combo',
        blank=True, 
        verbose_name="膚質"
    )
    
    notes = models.TextField(blank=True, verbose_name="備註")
    
    # 這裡就是報錯說找不到的 created_at
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="加入時間")

    def __str__(self):
        return f"{self.name} ({self.phone})"

    # === 4. 自動生成編號的邏輯 ===
    def save(self, *args, **kwargs):
        if not self.customer_code:
            # 先存一次取得 ID
            super().save(*args, **kwargs)
            # 產生編號 C000x
            self.customer_code = f"C{str(self.id).zfill(4)}"
            # 再存一次
            kwargs['force_insert'] = False 
            super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    class Meta:
        verbose_name = "客戶"
        verbose_name_plural = "客戶資料"

# 2. 客戶照片（前後對比）
class CustomerPhoto(models.Model):
    TAG_CHOICES = [
        ('before', 'Before (使用前)'),
        ('after', 'After (使用後)'),
    ]
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='photos', verbose_name="客戶")
    photo = models.ImageField(upload_to='customer_photos/%Y/%m/', verbose_name="照片")
    tag = models.CharField(max_length=10, choices=TAG_CHOICES, verbose_name="標籤")
    taken_date = models.DateField(default=timezone.now, verbose_name="拍攝日期")
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="上傳時間")

    class Meta:
        verbose_name = "客戶照片"
        verbose_name_plural = "客戶照片集"

# ... (上面的代碼保持不變)

# 3.=== 新增：客戶同意書/文件 ===
class CustomerConsent(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    title = models.CharField(max_length=100, verbose_name="文件名稱")
    file = models.FileField(upload_to='customer_consents/', verbose_name="檔案")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.customer.name} - {self.title}"
    
    # 判斷是不是圖片 (用來決定前端要顯示圖示還是縮圖)
    def is_image(self):
        name = self.file.name.lower()
        return name.endswith('.jpg') or name.endswith('.jpeg') or name.endswith('.png')
    class Meta:
        verbose_name = "同意書"
        verbose_name_plural = "同意書記錄"

# 4. 服務項目
class Service(models.Model):
    name = models.CharField(max_length=100, verbose_name="服務名稱")
    duration_minutes = models.PositiveIntegerField(verbose_name="時長(分鐘)")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="價格")
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="成本")
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name="佣金比例(%)")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "服務項目"
        verbose_name_plural = "服務項目表"

# 5. 庫存商品
class Product(models.Model):
    sku = models.CharField(max_length=50, unique=True, verbose_name="SKU編號")
    name = models.CharField(max_length=100, verbose_name="商品名稱")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="售價")
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="成本價")
    current_stock = models.IntegerField(default=0, verbose_name="目前庫存")
    reorder_threshold = models.IntegerField(default=5, verbose_name="低庫存警示值")

    def __str__(self):
        return f"{self.name} (庫存: {self.current_stock})"

    class Meta:
        verbose_name = "商品"
        verbose_name_plural = "商品庫存"

# 6. 員工資料
class Staff(models.Model):
    name = models.CharField(max_length=100, verbose_name="員工姓名")
    role = models.CharField(max_length=50, verbose_name="職位")
    base_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="底薪")
    commission_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name="佣金比例(%)")
    
    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "員工"
        verbose_name_plural = "員工資料"

# 7. 預約記錄
class Appointment(models.Model):
    STATUS_CHOICES = [
        ('pending', '待付款/待確認'),
        ('confirmed', '已確認'),
        ('cancelled', '已取消'),
        ('completed', '已完成'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, verbose_name="客戶")
    service = models.ForeignKey(Service, on_delete=models.CASCADE, verbose_name="服務項目")
    staff = models.ForeignKey(Staff, on_delete=models.CASCADE, verbose_name="負責員工")
    start_datetime = models.DateTimeField(verbose_name="開始時間")
    end_datetime = models.DateTimeField(verbose_name="結束時間")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="狀態")
    
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="訂金金額")
    deposit_paid = models.BooleanField(default=False, verbose_name="訂金已付")
    payment_txn_id = models.CharField(max_length=100, blank=True, verbose_name="交易編號")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="建立時間")

    def clean(self):
        # 簡單檢查：結束時間必須晚於開始時間
        if self.end_datetime <= self.start_datetime:
            raise ValidationError("結束時間必須晚於開始時間")

    def __str__(self):
        return f"{self.customer} - {self.start_datetime.strftime('%Y-%m-%d %H:%M')}"

    class Meta:
        verbose_name = "預約"
        verbose_name_plural = "預約記錄"
        ordering = ['-start_datetime']

# 8. 銷售訂單 (POS)
class SalesOrder(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="客戶")
    staff = models.ForeignKey(Staff, on_delete=models.SET_NULL, null=True, verbose_name="銷售員工")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="總金額")
    payment_method = models.CharField(max_length=50, verbose_name="付款方式")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="交易時間")

    def __str__(self):
        return f"Order #{self.id} - {self.total_amount}"

    class Meta:
        verbose_name = "銷售訂單"
        verbose_name_plural = "銷售紀錄"

# 9. 銷售明細
class SalesItem(models.Model):
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="商品")
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="服務")
    qty = models.IntegerField(default=1, verbose_name="數量")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="單價")

    class Meta:
        verbose_name = "銷售明細"
        verbose_name_plural = "銷售明細"

# 10. 庫存變動紀錄
class InventoryTransaction(models.Model):
    REASON_CHOICES = [
        ('sale', '銷售扣除'),
        ('restock', '進貨'),
        ('adjustment', '調整'),
    ]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="商品")
    change_qty = models.IntegerField(verbose_name="變動數量")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, verbose_name="變動原因")
    ref_order = models.ForeignKey(SalesOrder, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="關聯訂單")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="記錄時間")

    class Meta:
        verbose_name = "庫存變動"
        verbose_name_plural = "庫存記錄"

# ... (上面是原本的代碼) ...

# 11. 佣金紀錄 (新增)
class Commission(models.Model):
    staff = models.ForeignKey(Staff, on_delete=models.CASCADE, verbose_name="員工")
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, verbose_name="來源訂單")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="佣金金額")
    date = models.DateField(auto_now_add=True, verbose_name="日期")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="建立時間")

    def __str__(self):
        return f"{self.staff.name} - ${self.amount}"

    class Meta:
        verbose_name = "佣金紀錄"
        verbose_name_plural = "佣金紀錄"
