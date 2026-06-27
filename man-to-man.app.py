import tkinter as tk
from tkinter import messagebox, simpledialog, Listbox, Scrollbar, END
import json
import os
from datetime import datetime, timedelta
import time

# Constants
DATA_FILE = 'cafe_data.json'
MENU_PASSWORD = "admin" # Consider storing this securely, not hardcoded in a real app

class Room:
    def __init__(self, room_id, hourly_rate_state1, hourly_rate_state2, current_state=None):
        self.room_id = room_id
        self.is_occupied = False
        self.start_time = None
        self.hourly_rate_state1 = hourly_rate_state1
        self.hourly_rate_state2 = hourly_rate_state2
        self.current_state = current_state # 1 or 2, can be None initially for unoccupied rooms
        self.orders = [] # List of {'item': item_dict, 'quantity': quantity}
        self.state_change_log = [] # To log when state changes occurred during a session

    def start(self, initial_state):
        if not self.is_occupied:
            if initial_state not in [1, 2]:
                raise ValueError("Initial state must be 1 or 2.")
            self.is_occupied = True
            self.start_time = datetime.now()
            self.current_state = initial_state
            self.state_change_log = [{
                "timestamp": self.start_time.isoformat(),
                "state": self.current_state,
                "rate": self.get_current_hourly_rate()
            }]
            return True
        return False

    def end(self):
        if self.is_occupied:
            self.is_occupied = False
            return False
        return False

    def get_current_hourly_rate(self):
        # Fallback to state 1 rate if current_state is None (for old data/uninitialized rooms)
        if self.current_state is None:
            return self.hourly_rate_state1
        return self.hourly_rate_state1 if self.current_state == 1 else self.hourly_rate_state2

    def change_state(self, new_state):
        if new_state not in [1, 2]:
            return False
        if self.current_state != new_state:
            # Only allow state change if room is occupied and has a start time
            if self.is_occupied and self.start_time:
                self.current_state = new_state
                # Log the change of state within the active session
                self.state_change_log.append({
                    "timestamp": datetime.now().isoformat(),
                    "state": self.current_state,
                    "rate": self.get_current_hourly_rate()
                })
                return True
            else:
                # If room not occupied, just update the state without logging a session change
                self.current_state = new_state
                return True # Indicate state was changed, but not part of active session log
        return False

    def calculate_cost(self):
        if not self.start_time:
            return 0, "الغرفة غير مستخدمة.", []

        end_time = datetime.now()
        total_room_cost = 0.0
        details = []

        # If there's no state change log or only one entry, calculate simply
        if not self.state_change_log or len(self.state_change_log) == 1:
            duration = end_time - self.start_time
            room_cost = (duration.total_seconds() / 3600) * self.get_current_hourly_rate()
            total_room_cost = room_cost
            
            hours, remainder = divmod(int(duration.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            
            details.append(f"وقت البدء: {self.start_time.strftime('%H:%M:%S')}")
            details.append(f"وقت الانتهاء: {end_time.strftime('%H:%M:%S')}")
            details.append(f"المدة: {hours} ساعة و {minutes} دقيقة")
            details.append(f"السعر الحالي: {self.get_current_hourly_rate():.2f} ج.م/ساعة (حالة {self.current_state})")
            details.append(f"تكلفة الغرفة: {room_cost:.2f} ج.م")

        else:
            # Calculate cost based on logged state changes
            sorted_log = sorted(self.state_change_log, key=lambda x: x['timestamp'])
            
            # Add current time and state as a final "log" entry for calculation
            # This is temporary for calculation and not added to actual log
            calculation_log = list(sorted_log)
            # Only add if the current state isn't already the last logged state or if session is ongoing
            if not calculation_log or datetime.fromisoformat(calculation_log[-1]['timestamp']) < end_time:
                calculation_log.append({
                    "timestamp": end_time.isoformat(),
                    "state": self.current_state,
                    "rate": self.get_current_hourly_rate()
                })

            details.append(f"وقت البدء: {self.start_time.strftime('%H:%M:%S')}")
            
            for i in range(len(calculation_log) - 1):
                start_segment_time = datetime.fromisoformat(calculation_log[i]['timestamp'])
                end_segment_time = datetime.fromisoformat(calculation_log[i+1]['timestamp'])
                segment_rate = calculation_log[i]['rate']
                segment_state = calculation_log[i]['state']

                segment_duration = end_segment_time - start_segment_time
                segment_cost = (segment_duration.total_seconds() / 3600) * segment_rate
                total_room_cost += segment_cost

                hours, remainder = divmod(int(segment_duration.total_seconds()), 3600)
                minutes, seconds = divmod(remainder, 60)

                details.append(f"  - من {start_segment_time.strftime('%H:%M:%S')} إلى {end_segment_time.strftime('%H:%M:%S')}:")
                details.append(f"    - المدة: {hours} ساعة و {minutes} دقيقة (حالة {segment_state})")
                details.append(f"    - السعر: {segment_rate:.2f} ج.م/ساعة")
                details.append(f"    - التكلفة الجزئية: {segment_cost:.2f} ج.م")

            details.append(f"وقت الانتهاء: {end_time.strftime('%H:%M:%S')}")
            details.append(f"التكلفة الكلية للغرفة: {total_room_cost:.2f} ج.م")

        return total_room_cost, "", details


    def add_order(self, item, quantity):
        # Check if item already in orders, then update quantity
        for order in self.orders:
            if order['item']['name'] == item['name']:
                order['quantity'] += quantity
                return
        self.orders.append({'item': item, 'quantity': quantity})

    def get_orders_bill(self):
        total_orders_cost = sum(order['item']['price'] * order['quantity'] for order in self.orders)
        return total_orders_cost

    def reset(self):
        self.is_occupied = False
        self.start_time = None
        self.orders = []
        self.state_change_log = []
        self.current_state = None # Reset state to None when room is unoccupied

    def to_dict(self):
        return {
            'room_id': self.room_id,
            'is_occupied': self.is_occupied,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'hourly_rate_state1': self.hourly_rate_state1,
            'hourly_rate_state2': self.hourly_rate_state2,
            'current_state': self.current_state,
            'orders': self.orders,
            'state_change_log': self.state_change_log
        }

    @classmethod
    def from_dict(cls, data):
        room = cls(data['room_id'], data['hourly_rate_state1'], data['hourly_rate_state2'], data.get('current_state'))
        room.is_occupied = data['is_occupied']
        room.start_time = datetime.fromisoformat(data['start_time']) if data['start_time'] else None
        room.orders = data['orders']
        room.state_change_log = data.get('state_change_log', []) # New field, handle old data
        return room


class PSRoomManager:
    def __init__(self, master):
        self.master = master
        master.title("نظام إدارة غرف وكافيه")
        master.geometry("1000x800")
        master.resizable(False, False)
        master.configure(bg="#F0F0F0")

        self.rooms = []
        self.menu_items = []
        self.bill_history = []
        self.general_transactions = [] # For general income/expenses
        self.credit_accounts = [] # For customer debts
        self.stock_transactions = [] # لتسجيل حركة المخزون

        self.load_data()
        if not self.rooms or len(self.rooms) != 6: # Initialize rooms if data file was empty or new, or if room count is wrong
            self.setup_initial_rooms()
            self.save_data() # Save initial setup immediately

        self.create_widgets()
        self.update_all_room_buttons_periodically()

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f: # Specify encoding
                    data = json.load(f)
                    self.rooms = [Room.from_dict(d) for d in data.get('rooms', [])]
                    self.menu_items = data.get('menu_items', [])
                    self.bill_history = data.get('bill_history', [])
                    self.general_transactions = data.get('general_transactions', [])
                    self.credit_accounts = data.get('credit_accounts', [])
                    self.stock_transactions = data.get('stock_transactions', []) # تحميل حركة المخزون
                    print("Data loaded successfully.")
            except json.JSONDecodeError:
                messagebox.showerror("خطأ في التحميل", "ملف البيانات تالف. سيتم البدء ببيانات جديدة.")
                self.rooms = []
                self.menu_items = []
                self.bill_history = []
                self.general_transactions = []
                self.credit_accounts = []
                self.stock_transactions = []
            except Exception as e:
                messagebox.showerror("خطأ في التحميل", f"حدث خطأ أثناء تحميل البيانات: {e}. سيتم البدء ببيانات جديدة.")
                self.rooms = []
                self.menu_items = []
                self.bill_history = []
                self.general_transactions = []
                self.credit_accounts = []
                self.stock_transactions = []
        else:
            print("No data file found. Starting with new data.")
            self.stock_transactions = []

    def save_data(self):
        data = {
            'rooms': [room.to_dict() for room in self.rooms],
            'menu_items': self.menu_items,
            'bill_history': self.bill_history,
            'general_transactions': self.general_transactions,
            'credit_accounts': self.credit_accounts,
            'stock_transactions': self.stock_transactions # حفظ حركة المخزون
        }
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f: # Specify encoding
                json.dump(data, f, indent=4, ensure_ascii=False) # ensure_ascii=False for Arabic
            print("Data saved successfully.")
        except Exception as e:
            messagebox.showerror("خطأ في الحفظ", f"حدث خطأ أثناء حفظ البيانات: {e}")

    def save_menu_items(self):
        # This is called by manage_menu, so we save the whole data state
        self.save_data()

    def save_bill_history(self, record):
        self.bill_history.append(record)
        self.save_data()

    def save_business_transactions(self, new_transaction_record):
        self.general_transactions.append(new_transaction_record)
        self.save_data()

    def add_to_credit_accounts(self, customer_name, amount, room_id=None, description=""):
        customer_name = customer_name.strip()
        if not customer_name:
            messagebox.showwarning("خطأ", "اسم العميل لا يمكن أن يكون فارغًا.", parent=self.master)
            return

        found = False
        for account in self.credit_accounts:
            if account['customer_name'].lower() == customer_name.lower():
                account['total_credit_amount'] += amount
                account['transactions'].append({
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "type": "دين جديد",
                    "amount": amount,
                    "room_id": room_id,
                    "description": description if description else (f"دين من فاتورة الغرفة {room_id}" if room_id else "دين عام")
                })
                found = True
                break
        
        if not found:
            self.credit_accounts.append({
                "customer_name": customer_name,
                "total_credit_amount": amount,
                "transactions": [{
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "type": "دين جديد",
                    "amount": amount,
                    "room_id": room_id,
                    "description": description if description else (f"دين من فاتورة الغرفة {room_id}" if room_id else "دين عام")
                }]
            })
        self.save_data() # Save after modifying credit accounts

    def save_credit_accounts(self):
        # This is called by settlement, so we save the whole data state
        self.save_data()

    def setup_initial_rooms(self):
        # Clear existing rooms to ensure fresh setup
        self.rooms = [] 
        
        # Rooms 1, 4, 5, 6
        for i in [1, 4, 5, 6]:
            self.rooms.append(Room(room_id=i, hourly_rate_state1=30.00, hourly_rate_state2=40.00))
        # Rooms 2, 3
        for i in [2, 3]:
            self.rooms.append(Room(room_id=i, hourly_rate_state1=25.00, hourly_rate_state2=35.00))
        
        # Sort rooms by room_id for consistent display
        self.rooms.sort(key=lambda room: room.room_id)

        # Add some default menu items (if not already present)
        if not self.menu_items:
            self.menu_items = [
                {"name": "شاي", "price": 5.00, "quantity": 50},
                {"name": "قهوة", "price": 8.00, "quantity": 40},
                {"name": "عصير برتقال", "price": 15.00, "quantity": 30},
                {"name": "ساندويتش جبنة", "price": 20.00, "quantity": 25},
                {"name": "مياه معدنية", "price": 4.00, "quantity": 100}
            ]
        # save_data() is called after setup_initial_rooms in __init__

    def create_widgets(self):
        self.main_frame = tk.Frame(self.master, bg="#F0F0F0", padx=20, pady=20)
        self.main_frame.pack(fill="both", expand=True)

        # Room Buttons
        self.room_buttons_frame = tk.LabelFrame(self.main_frame, text="الغرف", font=('Arial', 16, 'bold'), bg="#E0E0E0", fg="#333", padx=15, pady=15)
        self.room_buttons_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        self.room_buttons = []
        for i, room in enumerate(self.rooms):
            btn = tk.Button(self.room_buttons_frame, text=f"غرفة {room.room_id}",
                            command=lambda idx=i: self.room_button_click(idx),
                            font=('Arial', 14, 'bold'), width=35, height=7, bd=2, relief="raised")
            btn.grid(row=i // 2, column=i % 2, padx=10, pady=10)
            self.room_buttons.append(btn)
            self.update_room_button_display(i)

        # Main Control Buttons
        self.control_buttons_frame = tk.LabelFrame(self.main_frame, text="الخيارات", font=('Arial', 16, 'bold'), bg="#E0E0E0", fg="#333", padx=15, pady=15)
        self.control_buttons_frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        button_font = ('Arial', 12)
        button_height = 2
        button_width = 20

        tk.Button(self.control_buttons_frame, text="إدارة القائمة", command=self._prompt_menu_password, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="عرض القائمة", command=self.show_menu, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="إضافة معاملة تجارية", command=self.add_business_transaction, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="عرض المعاملات التجارية", command=self.show_business_transactions, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="عرض سجل الفواتير", command=self.show_history, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="طلب للضيف", command=self.order_for_guest, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="طلب للموظف", command=self.order_for_staff, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="عرض حسابات الائتمان", command=self.show_credit_accounts, font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="تسوية حساب ائتمان", command=self.settle_credit_account, font=button_font, height=button_height, width=button_width).pack(pady=5)

        # New: Reports
        tk.Button(self.control_buttons_frame, text="تقرير عام", command=lambda: self.generate_report_window("general"), font=button_font, height=button_height, width=button_width).pack(pady=5)
        tk.Button(self.control_buttons_frame, text="تقرير طلبات (ضيوف/موظفين)", command=lambda: self.generate_report_window("guest_staff"), font=button_font, height=button_height, width=button_width).pack(pady=5)
        # إضافة زر تقرير المخزون
        tk.Button(self.control_buttons_frame, text="تقرير المخزون", command=self.generate_stock_report_window, font=button_font, height=button_height, width=button_width).pack(pady=5)

        # Button to manage room rates
        tk.Button(self.control_buttons_frame, text="إدارة أسعار الغرف", command=self.manage_room_rates, font=button_font, height=button_height, width=button_width).pack(pady=5)


        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=1)
        self.main_frame.grid_rowconfigure(0, weight=1)

    def update_room_button_display(self, idx):
        room = self.rooms[idx]
        if room.is_occupied:
            self.room_buttons[idx].config(bg="#FFCCCC", fg="red", text=f"غرفة {room.room_id}\n(مشغولة - حالة {room.current_state})") # Light red for occupied
        else:
            self.room_buttons[idx].config(bg="#CCFFCC", fg="green", text=f"غرفة {room.room_id}\n(متاحة)") # Light green for available

    def update_all_room_buttons_periodically(self):
        for i in range(len(self.rooms)):
            self.update_room_button_display(i)
        self.master.after(5000, self.update_all_room_buttons_periodically) # Update every 5 seconds

    def room_button_click(self, idx):
        room = self.rooms[idx]
        if room.is_occupied:
            self.show_room_options(idx)
        else:
            self.prompt_initial_state_and_start(idx)

    def prompt_initial_state_and_start(self, idx):
        """Prompts the user to select the initial state (1 or 2) for the room."""
        room = self.rooms[idx]

        state_selection_win = tk.Toplevel(self.master)
        state_selection_win.title(f"بدء الغرفة {room.room_id}")
        state_selection_win.geometry("300x200")
        state_selection_win.transient(self.master) # Make it on top of main window
        state_selection_win.grab_set() # Make it modal

        tk.Label(state_selection_win, text=f"اختر الحالة الأولية للغرفة {room.room_id}:", font=('Arial', 14, 'bold')).pack(pady=10)

        def select_state(state):
            state_selection_win.destroy()
            self.start_room_session(idx, state)

        tk.Button(state_selection_win, text=f"حالة 1 ({room.hourly_rate_state1:.2f} ج.م/ساعة)", 
                  command=lambda: select_state(1), font=('Arial', 12), height=2).pack(pady=5)
        tk.Button(state_selection_win, text=f"حالة 2 ({room.hourly_rate_state2:.2f} ج.م/ساعة)", 
                  command=lambda: select_state(2), font=('Arial', 12), height=2).pack(pady=5)
        
        self.master.wait_window(state_selection_win) # Wait for this window to close

    def start_room_session(self, idx, initial_state):
        room = self.rooms[idx]
        if room.start(initial_state):
            messagebox.showinfo("بدء الجلسة", f"تم بدء جلسة الغرفة {room.room_id} بالحالة {initial_state}.", parent=self.master)
            self.update_room_button_display(idx)
            self.save_data()
        else:
            messagebox.showwarning("خطأ", f"الغرفة {room.room_id} مشغولة بالفعل.", parent=self.master)

    def show_room_options(self, idx):
        room = self.rooms[idx]
        options_win = tk.Toplevel(self.master)
        options_win.title(f"خيارات الغرفة {room.room_id}")
        options_win.geometry("300x450") # Increased height for new options

        dialog_font = ('Arial', 12)

        tk.Label(options_win, text=f"الغرفة {room.room_id}", font=('Arial', 16, 'bold')).pack(pady=10)

        # Room usage details
        room_cost, status_msg, room_usage_details_list = room.calculate_cost()
        for detail in room_usage_details_list:
            tk.Label(options_win, text=detail, font=dialog_font, anchor='w').pack(fill='x', padx=10)

        # Cafe orders for this room
        tk.Label(options_win, text=f"إجمالي طلبات الكافيه: {room.get_orders_bill():.2f} ج.م", font=dialog_font, anchor='w').pack(fill='x', padx=10, pady=5)

        # --- New State Change Options ---
        tk.Label(options_win, text=f"الحالة الحالية: {room.current_state} (سعر: {room.get_current_hourly_rate():.2f} ج.م/ساعة)", font=dialog_font, fg="blue").pack(pady=5)

        def set_room_state(state):
            if room.change_state(state):
                messagebox.showinfo("تغيير الحالة", f"تم تغيير حالة الغرفة {room.room_id} إلى حالة {state}.", parent=options_win)
                self.save_data()
                self.update_room_button_display(idx)
                options_win.destroy() # Close and reopen to refresh details
                self.show_room_options(idx)
            else:
                messagebox.showwarning("خطأ", f"الغرفة {room.room_id} هي بالفعل في الحالة {state}.", parent=options_win)

        tk.Button(options_win, text=f"تحويل إلى حالة 1 ({room.hourly_rate_state1:.2f} ج.م/ساعة)", 
                  command=lambda: set_room_state(1), font=dialog_font, height=1).pack(pady=3)
        tk.Button(options_win, text=f"تحويل إلى حالة 2 ({room.hourly_rate_state2:.2f} ج.م/ساعة)", 
                  command=lambda: set_room_state(2), font=dialog_font, height=1).pack(pady=3)
        # --- End New State Change Options ---


        tk.Button(options_win, text="إضافة طلب كافيه", command=lambda: self.add_cafe_order(idx, options_win), font=dialog_font, height=2).pack(pady=5)
        tk.Button(options_win, text="إنهاء الجلسة وإصدار الفاتورة", command=lambda: self.make_bill(idx, room_usage_details_list, options_win), font=dialog_font, height=2).pack(pady=5)
        tk.Button(options_win, text="إغلاق", command=options_win.destroy, font=dialog_font, height=2).pack(pady=5)

    def add_cafe_order(self, room_idx, parent_win):
        room = self.rooms[room_idx]
        order_win = tk.Toplevel(parent_win)
        order_win.title(f"طلب كافيه للغرفة {room.room_id}")
        order_win.geometry("400x500")

        dialog_font = ('Arial', 14)

        tk.Label(order_win, text="اختر عناصر القائمة والكمية:", font=('Arial', 16, 'bold')).pack(pady=10)

        list_frame = tk.Frame(order_win)
        list_frame.pack(pady=5, padx=20, fill="both", expand=True)

        menu_listbox = Listbox(list_frame, font=dialog_font)
        menu_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=menu_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        menu_listbox.config(yscrollcommand=scrollbar.set)

        def refresh_menu_display():
            menu_listbox.delete(0, END)
            for item in self.menu_items:
                menu_listbox.insert(END, f"{item['name']} - {item['price']:.2f} ج.م (متوفر: {item['quantity']})")
        
        refresh_menu_display()

        def add_to_room_order():
            selected_indices = menu_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد عنصر من القائمة.", parent=order_win)
                return

            selected_idx = selected_indices[0]
            selected_item = self.menu_items[selected_idx]

            try:
                quantity = simpledialog.askinteger("إدخال الكمية", f"أدخل الكمية لـ {selected_item['name']}:", parent=order_win, minvalue=1, maxvalue=selected_item['quantity'])
                if quantity is None: # User cancelled
                    return
            except Exception:
                messagebox.showerror("خطأ", "أدخل كمية رقمية صحيحة.", parent=order_win)
                return

            if quantity > selected_item['quantity']:
                messagebox.showwarning("كمية غير كافية", f"لا توجد كمية كافية من {selected_item['name']} في المخزون. المتوفر: {selected_item['quantity']}", parent=order_win)
                return

            room.add_order(selected_item, quantity)
            selected_item['quantity'] -= quantity # Deduct from stock
            self.save_menu_items() # Save updated stock
            
            # تسجيل حركة المخزون
            self.stock_transactions.append({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "item": selected_item['name'],
                "change": -quantity,
                "destination": f"غرفة {room.room_id}",
                "remaining": selected_item['quantity']
            })
            self.save_data() # Save stock transaction
            
            refresh_menu_display() # Update menu display
            self.save_data() # Save overall data including room orders

            messagebox.showinfo("تمت الإضافة", f"تمت إضافة {quantity}x {selected_item['name']} إلى طلب الغرفة {room.room_id}.", parent=order_win)

        # Add button for adding selected item to order - THIS WAS MISSING
        tk.Button(order_win, text="إضافة للطلب", command=add_to_room_order, font=dialog_font, height=2).pack(pady=10)

        tk.Button(order_win, text="إغلاق", command=order_win.destroy, font=dialog_font, height=2).pack(pady=5)

    def make_bill(self, idx, room_usage_details_list_old, parent_win): # room_usage_details_list_old is now deprecated, we recalculate
        room = self.rooms[idx]
        parent_win.destroy() # Close options window

        bill_win = tk.Toplevel(self.master)
        bill_win.title(f"فاتورة الغرفة {room.room_id}")
        bill_win.geometry("500x750")

        bill_label_font = ('Arial', 14, 'bold')
        bill_item_font = ('Arial', 12)

        tk.Label(bill_win, text="فاتورة تفصيلية", font=('Arial', 18, 'bold')).pack(pady=10)

        room_cost, status_msg, room_usage_details_list_recalculated = room.calculate_cost() # Recalculate for final bill
        orders_bill = room.get_orders_bill()
        total_bill_final = room_cost + orders_bill

        # Display Room Usage Details (recalculated to be accurate)
        tk.Label(bill_win, text="تفاصيل استخدام الغرفة:", font=bill_label_font, anchor='w').pack(fill='x', padx=20, pady=5)
        for detail in room_usage_details_list_recalculated:
            tk.Label(bill_win, text=f"  - {detail}", font=bill_item_font, anchor='w').pack(fill='x', padx=30)
        tk.Label(bill_win, text=f"تكلفة الغرفة: {room_cost:.2f} ج.م", font=bill_label_font, anchor='w').pack(fill='x', padx=20, pady=5)

        # Display Cafe Orders
        if room.orders:
            tk.Label(bill_win, text="طلبات الكافيه:", font=bill_label_font, anchor='w').pack(fill='x', padx=20, pady=5)
            for order in room.orders:
                item_name = order['item']['name']
                quantity = order['quantity']
                price_per_item = order['item']['price']
                total_item_cost = quantity * price_per_item
                tk.Label(bill_win, text=f"  - {item_name} (x{quantity}) @ {price_per_item:.2f} = {total_item_cost:.2f} ج.م", font=bill_item_font, anchor='w').pack(fill='x', padx=30)
            tk.Label(bill_win, text=f"إجمالي طلبات الكافيه: {orders_bill:.2f} ج.م", font=bill_label_font, anchor='w').pack(fill='x', padx=20, pady=5)
        else:
            tk.Label(bill_win, text="لا توجد طلبات كافيه.", font=bill_label_font, anchor='w').pack(fill='x', padx=20, pady=5)

        tk.Label(bill_win, text=f"الإجمالي المستحق: {total_bill_final:.2f} ج.م", font=('Arial', 16, 'bold'), fg="blue").pack(pady=10)

        # Payment options
        tk.Label(bill_win, text="طريقة الدفع:", font=bill_label_font).pack(pady=5)
        
        payment_amount_entry = tk.Entry(bill_win, font=bill_label_font, width=20)
        payment_amount_entry.pack(pady=5)
        payment_amount_entry.insert(0, f"{total_bill_final:.2f}") # Pre-fill with total amount

        def process_payment(payment_type):
            try:
                paid_amount_str = payment_amount_entry.get()
                paid_amount = float(paid_amount_str)
            except ValueError:
                messagebox.showerror("خطأ", "الرجاء إدخال مبلغ رقمي صحيح.", parent=bill_win)
                return

            if paid_amount <= 0:
                messagebox.showwarning("خطأ", "مبلغ الدفع يجب أن يكون أكبر من صفر.", parent=bill_win)
                return

            if payment_type == "full":
                # Ensure full amount is entered or automatically set
                if paid_amount < total_bill_final - 0.01: # Add tolerance for float comparison
                    confirm = messagebox.askyesno("دفع غير كامل", f"المبلغ المدفوع {paid_amount:.2f} ج.م أقل من الإجمالي {total_bill_final:.2f} ج.م. هل تريد الدفع الجزئي وتسجيل الباقي كدين؟", parent=bill_win)
                    if confirm:
                        payment_type = "partial_credit"
                    else:
                        return # User cancelled partial payment, stays on bill window
                else: # paid_amount >= total_bill_final, consider it full payment
                    paid_amount = total_bill_final # Cap at total bill for full payment type

            # Common logic for recording transaction
            transaction_type = "Room Bill"
            transaction_desc = f"فاتورة الغرفة {room.room_id}"
            
            # Add room usage details to transaction description for general report context
            if room_usage_details_list_recalculated:
                # Summarize state changes for description
                state_changes_summary = ", ".join([f"حالة {log['state']} بسعر {log['rate']:.2f}" for log in room.state_change_log])
                transaction_desc += f" (تفاصيل استخدام: {state_changes_summary})"
            if room.orders:
                transaction_desc += " + طلبات كافيه"


            # Record general business transaction for income (only if not credit payment)
            if payment_type != "partial_credit" or paid_amount > 0: # If full payment or partial cash payment
                transaction_record = {
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "type": transaction_type,
                    "description": transaction_desc,
                    "amount": paid_amount,
                    "payment_method": "نقدي" if payment_type == "full" or (payment_type == "partial_credit" and paid_amount > 0) else "دين", # This payment_method refers to the *paid* part
                    "room_id": room.room_id # Use actual room_id
                }
                self.save_business_transactions(transaction_record) # Save to general transactions

            # Add to bill history
            bill_record = {
                "room_id": room.room_id, # Use actual room_id
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "room_cost": room_cost,
                "orders_bill": orders_bill,
                "total_bill": total_bill_final,
                "paid_amount": paid_amount,
                "remaining_credit": 0 # Default to 0, update if partial_credit
            }

            remaining_balance = total_bill_final - paid_amount

            if payment_type == "partial_credit":
                if remaining_balance > 0.01: # Check for positive remaining balance
                    customer_name = simpledialog.askstring("تسجيل دين", "أدخل اسم العميل لتسجيل الدين:", parent=bill_win)
                    if customer_name:
                        self.add_to_credit_accounts(customer_name, remaining_balance, room.room_id) # Use actual room_id
                        bill_record['remaining_credit'] = remaining_balance
                        messagebox.showinfo("تم الدفع الجزئي", f"تم تسجيل دفعة {paid_amount:.2f} ج.م. المبلغ المتبقي {remaining_balance:.2f} ج.م تم تسجيله كدين لـ {customer_name}.", parent=bill_win)
                    else:
                        messagebox.showwarning("خطأ", "اسم العميل مطلوب لتسجيل الدين.", parent=bill_win)
                        return # Do not finalize bill if credit not recorded
                else: # Effectively full payment if remaining is zero or negative
                    messagebox.showinfo("تم الدفع بالكامل", f"تمت تسوية الفاتورة بمبلغ {paid_amount:.2f} ج.م.", parent=bill_win)
            else: # Full payment (cash or credit from account)
                messagebox.showinfo("تم الدفع بالكامل", f"تمت تسوية الفاتورة بمبلغ {paid_amount:.2f} ج.م.", parent=bill_win)

            self.save_bill_history(bill_record) # Save the bill record
            # Reset room state only after successful payment/credit recording
            room.reset()
            self.update_room_button_display(idx)
            self.save_data() # Save updated room state after reset
            bill_win.destroy()

        tk.Button(bill_win, text="دفع نقداً (كلي)", command=lambda: process_payment("full"), font=bill_label_font, height=2).pack(pady=5)
        tk.Button(bill_win, text="دفع جزئي / تسجيل دين", command=lambda: process_payment("partial_credit"), font=bill_label_font, height=2).pack(pady=5)
        tk.Button(bill_win, text="إغلاق", command=bill_win.destroy, font=bill_label_font, height=2).pack(pady=5)

    def show_history(self):
        """Displays the entire bill history in a new scrollable window."""
        history_win = tk.Toplevel(self.master)
        history_win.title("سجل الفواتير")
        history_win.geometry("800x600")

        tk.Label(history_win, text="سجل الفواتير التاريخي", font=('Arial', 18, 'bold')).pack(pady=10)

        # Create a frame to hold the Listbox and Scrollbar
        list_frame = tk.Frame(history_win)
        list_frame.pack(pady=10, padx=20, fill="both", expand=True)

        history_listbox = Listbox(list_frame, font=('Arial', 12), height=20)
        history_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=history_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        history_listbox.config(yscrollcommand=scrollbar.set)

        if not self.bill_history:
            history_listbox.insert(END, "لا يوجد سجل فواتير متاح.")
        else:
            for bill in reversed(self.bill_history): # Show most recent first
                date_time = bill.get('date', 'N/A')
                room_id = bill.get('room_id', 'N/A')
                total_bill = bill.get('total_bill', 0.0)
                paid_amount = bill.get('paid_amount', 0.0)
                remaining_credit = bill.get('remaining_credit', 0.0)
                entry_text = f"الغرفة {room_id} - التاريخ: {date_time} - الإجمالي: {total_bill:.2f} ج.م - المدفوع: {paid_amount:.2f} ج.م"
                if remaining_credit > 0:
                    entry_text += f" - دين: {remaining_credit:.2f} ج.م"
                history_listbox.insert(END, entry_text)

        tk.Button(history_win, text="إغلاق", command=history_win.destroy, font=('Arial', 14), height=2).pack(pady=10)

    def _prompt_menu_password(self):
        """Prompts for the menu management password before opening the menu management window."""
        password = simpledialog.askstring("إدارة القائمة", "أدخل كلمة مرور إدارة القائمة:", show='*', parent=self.master)
        if password == MENU_PASSWORD:
            self.manage_menu()
        else:
            messagebox.showerror("خطأ", "كلمة مرور غير صحيحة.", parent=self.master)

    def manage_menu(self):
        """ Opens a new window for managing menu items: add, edit, delete, and adjust quantity. """
        menu_mng_win = tk.Toplevel(self.master)
        menu_mng_win.title("إدارة القائمة")
        menu_mng_win.geometry("600x700")

        dialog_font = ('Arial', 12)

        tk.Label(menu_mng_win, text="إدارة عناصر الكافيه", font=('Arial', 18, 'bold')).pack(pady=10)

        # Frame for Listbox
        list_frame = tk.Frame(menu_mng_win)
        list_frame.pack(pady=5, padx=20, fill="both", expand=True)

        menu_listbox = Listbox(list_frame, font=dialog_font)
        menu_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=menu_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        menu_listbox.config(yscrollcommand=scrollbar.set)

        def refresh_menu_listbox():
            menu_listbox.delete(0, END)
            for item in self.menu_items:
                menu_listbox.insert(END, f"{item['name']} - {item['price']:.2f} ج.م (متوفر: {item['quantity']})")
        
        refresh_menu_listbox() # Initial populate

        def add_item():
            name = simpledialog.askstring("إضافة عنصر", "اسم العنصر:", parent=menu_mng_win)
            if not name:
                return
            try:
                price = simpledialog.askfloat("إضافة عنصر", "سعر العنصر:", parent=menu_mng_win)
                if price is None:
                    return
                quantity = simpledialog.askinteger("إضافة عنصر", "الكمية الأولية:", parent=menu_mng_win, minvalue=0)
                if quantity is None:
                    return
            except Exception:
                messagebox.showerror("خطأ", "أدخل قيمًا رقمية صحيحة للسعر والكمية.", parent=menu_mng_win)
                return

            # Check for duplicate item names (case-insensitive)
            if any(item['name'].lower() == name.lower() for item in self.menu_items):
                messagebox.showwarning("عنصر موجود", f"العنصر '{name}' موجود بالفعل في القائمة. الرجاء التعديل بدلاً من الإضافة.", parent=menu_mng_win)
                return

            self.menu_items.append({"name": name, "price": price, "quantity": quantity})
            self.save_menu_items()
            refresh_menu_listbox()
            messagebox.showinfo("تمت الإضافة", "تمت إضافة العنصر بنجاح.", parent=menu_mng_win)

        def edit_item():
            selected_indices = menu_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد عنصر لتعديله.", parent=menu_mng_win)
                return
            
            selected_idx = selected_indices[0]
            current_item = self.menu_items[selected_idx]

            new_name = simpledialog.askstring("تعديل عنصر", f"تعديل اسم العنصر ({current_item['name']}):", initialvalue=current_item['name'], parent=menu_mng_win)
            if new_name is None: return # User cancelled
            if not new_name:
                messagebox.showwarning("خطأ", "اسم العنصر لا يمكن أن يكون فارغًا.", parent=menu_mng_win)
                return

            try:
                new_price = simpledialog.askfloat("تعديل عنصر", f"تعديل سعر العنصر ({current_item['price']:.2f}):", initialvalue=current_item['price'], parent=menu_mng_win)
                if new_price is None: return # User cancelled
                if new_price < 0:
                    messagebox.showwarning("خطأ في السعر", "السعر لا يمكن أن يكون سالباً.", parent=menu_mng_win)
                    return
            except Exception:
                messagebox.showerror("خطأ", "أدخل قيمة رقمية صحيحة للسعر.", parent=menu_mng_win)
                return
            
            try:
                new_quantity = simpledialog.askinteger("تعديل عنصر", f"تعديل الكمية ({current_item['quantity']}):", initialvalue=current_item['quantity'], parent=menu_mng_win, minvalue=0)
                if new_quantity is None: return # User cancelled
            except Exception:
                messagebox.showerror("خطأ", "أدخل قيمة رقمية صحيحة للكمية.", parent=menu_mng_win)
                return

            # Check for duplicate names for other items
            for i, item in enumerate(self.menu_items):
                if i != selected_idx and item['name'].lower() == new_name.lower():
                    messagebox.showwarning("عنصر موجود", f"العنصر '{new_name}' موجود بالفعل في القائمة.", parent=menu_mng_win)
                    return

            # تسجيل حركة المخزون قبل التعديل
            old_quantity = current_item['quantity']
            change = new_quantity - old_quantity
            self.stock_transactions.append({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "item": current_item['name'],
                "change": change,
                "destination": "تعديل يدوي",
                "remaining": new_quantity
            })
            
            current_item['name'] = new_name
            current_item['price'] = new_price
            current_item['quantity'] = new_quantity
            self.save_menu_items()
            refresh_menu_listbox()
            messagebox.showinfo("تم التعديل", "تم تعديل العنصر بنجاح.", parent=menu_mng_win)

        def delete_item():
            selected_indices = menu_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد عنصر لحذفه.", parent=menu_mng_win)
                return
            
            selected_idx = selected_indices[0]
            item_to_delete = self.menu_items[selected_idx]
            
            confirm = messagebox.askyesno("تأكيد الحذف", f"هل أنت متأكد من حذف '{item_to_delete['name']}'؟", parent=menu_mng_win)
            if confirm:
                # تسجيل حركة المخزون عند الحذف
                self.stock_transactions.append({
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "item": item_to_delete['name'],
                    "change": -item_to_delete['quantity'],
                    "destination": "حذف من القائمة",
                    "remaining": 0
                })
                
                del self.menu_items[selected_idx]
                self.save_menu_items()
                refresh_menu_listbox()
                messagebox.showinfo("تم الحذف", "تم حذف العنصر بنجاح.", parent=menu_mng_win)

        def adjust_quantity():
            selected_indices = menu_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد عنصر لتعديل كميته.", parent=menu_mng_win)
                return
            
            selected_idx = selected_indices[0]
            current_item = self.menu_items[selected_idx]

            try:
                new_quantity = simpledialog.askinteger("تعديل الكمية", f"أدخل الكمية الجديدة لـ {current_item['name']} (الحالية: {current_item['quantity']}):", initialvalue=current_item['quantity'], parent=menu_mng_win, minvalue=0)
                if new_quantity is None: return
            except Exception:
                messagebox.showerror("خطأ", "أدخل قيمة رقمية صحيحة للكمية.", parent=menu_mng_win)
                return
            
            # تسجيل حركة المخزون
            old_quantity = current_item['quantity']
            change = new_quantity - old_quantity
            self.stock_transactions.append({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "item": current_item['name'],
                "change": change,
                "destination": "تعديل يدوي",
                "remaining": new_quantity
            })
            
            current_item['quantity'] = new_quantity
            self.save_menu_items()
            refresh_menu_listbox()
            messagebox.showinfo("تم التعديل", "تم تعديل الكمية بنجاح.", parent=menu_mng_win)

        # Buttons for menu management
        tk.Button(menu_mng_win, text="إضافة عنصر", command=add_item, font=dialog_font, height=2).pack(pady=5)
        tk.Button(menu_mng_win, text="تعديل عنصر", command=edit_item, font=dialog_font, height=2).pack(pady=5)
        tk.Button(menu_mng_win, text="حذف عنصر", command=delete_item, font=dialog_font, height=2).pack(pady=5)
        tk.Button(menu_mng_win, text="تعديل الكمية", command=adjust_quantity, font=dialog_font, height=2).pack(pady=5)
        tk.Button(menu_mng_win, text="إغلاق", command=menu_mng_win.destroy, font=dialog_font, height=2).pack(pady=5)

    def show_menu(self):
        """Displays the current menu items in a read-only scrollable window."""
        menu_win = tk.Toplevel(self.master)
        menu_win.title("قائمة الكافيه")
        menu_win.geometry("400x500")

        tk.Label(menu_win, text="قائمة عناصر الكافيه", font=('Arial', 18, 'bold')).pack(pady=10)

        list_frame = tk.Frame(menu_win)
        list_frame.pack(pady=10, padx=20, fill="both", expand=True)

        menu_listbox = Listbox(list_frame, font=('Arial', 12), height=15)
        menu_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=menu_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        menu_listbox.config(yscrollcommand=scrollbar.set)

        if not self.menu_items:
            menu_listbox.insert(END, "القائمة فارغة.")
        else:
            for item in self.menu_items:
                menu_listbox.insert(END, f"{item['name']} - {item['price']:.2f} ج.م (متوفر: {item['quantity']})")

        tk.Button(menu_win, text="إغلاق", command=menu_win.destroy, font=('Arial', 14), height=2).pack(pady=10)

    def order_for_guest(self):
        self._record_order("guest")

    def order_for_staff(self):
        self._record_order("staff")

    def _record_order(self, order_type):
        """Handles adding an order for a guest or staff, not tied to a specific room."""
        order_win = tk.Toplevel(self.master)
        order_win.title(f"طلب {'للضيف' if order_type == 'guest' else 'للموظف'}")
        order_win.geometry("400x500")

        dialog_font = ('Arial', 14)

        tk.Label(order_win, text="اختر عناصر القائمة والكمية:", font=('Arial', 16, 'bold')).pack(pady=10)

        list_frame = tk.Frame(order_win)
        list_frame.pack(pady=5, padx=20, fill="both", expand=True)

        menu_listbox = Listbox(list_frame, font=dialog_font)
        menu_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=menu_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        menu_listbox.config(yscrollcommand=scrollbar.set)

        def refresh_menu_display():
            menu_listbox.delete(0, END)
            for item in self.menu_items:
                menu_listbox.insert(END, f"{item['name']} - {item['price']:.2f} ج.م (متوفر: {item['quantity']})")
        
        refresh_menu_display()

        ordered_items_current_session = [] # To store items ordered in this specific dialog session

        def add_item_to_current_order():
            selected_indices = menu_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد عنصر من القائمة.", parent=order_win)
                return

            selected_idx = selected_indices[0]
            selected_item_from_menu = self.menu_items[selected_idx]

            try:
                quantity = simpledialog.askinteger("إدخال الكمية", f"أدخل الكمية لـ {selected_item_from_menu['name']}:", parent=order_win, minvalue=1, maxvalue=selected_item_from_menu['quantity'])
                if quantity is None: # User cancelled
                    return
            except Exception:
                messagebox.showerror("خطأ", "أدخل كمية رقمية صحيحة.", parent=order_win)
                return

            if quantity > selected_item_from_menu['quantity']:
                messagebox.showwarning("كمية غير كافية", f"لا توجد كمية كافية من {selected_item_from_menu['name']} في المخزون. المتوفر: {selected_item_from_menu['quantity']}", parent=order_win)
                return
            
            # Deduct from stock immediately for guest/staff orders
            selected_item_from_menu['quantity'] -= quantity
            self.save_menu_items() # Save updated stock
            refresh_menu_display() # Update menu display

            # Add to current session's ordered items
            found_in_session = False
            for item_in_session in ordered_items_current_session:
                if item_in_session['item']['name'] == selected_item_from_menu['name']:
                    item_in_session['quantity'] += quantity
                    found_in_session = True
                    break
            if not found_in_session:
                ordered_items_current_session.append({'item': selected_item_from_menu, 'quantity': quantity})
            
            # تسجيل حركة المخزون
            self.stock_transactions.append({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "item": selected_item_from_menu['name'],
                "change": -quantity,
                "destination": f"طلب {'ضيف' if order_type == 'guest' else 'موظف'}",
                "remaining": selected_item_from_menu['quantity']
            })
            self.save_data()

            messagebox.showinfo("تمت الإضافة", f"تمت إضافة {quantity}x {selected_item_from_menu['name']} إلى الطلب.", parent=order_win)
            update_current_order_display()

        def update_current_order_display():
            current_order_listbox.delete(0, END)
            total_cost = 0
            for order_entry in ordered_items_current_session:
                item_name = order_entry['item']['name']
                quantity = order_entry['quantity']
                price = order_entry['item']['price']
                cost = quantity * price
                total_cost += cost
                current_order_listbox.insert(END, f"{item_name} (x{quantity}) - {cost:.2f} ج.م")
            current_order_listbox.insert(END, "--------------------")
            current_order_listbox.insert(END, f"الإجمالي: {total_cost:.2f} ج.م")


        # Frame for current order display
        current_order_frame = tk.Frame(order_win)
        current_order_frame.pack(pady=5, padx=20, fill="both", expand=True)

        tk.Label(current_order_frame, text="الطلب الحالي:", font=('Arial', 14, 'bold')).pack(pady=5)
        current_order_listbox = Listbox(current_order_frame, font=dialog_font, height=5)
        current_order_listbox.pack(side="left", fill="both", expand=True)
        current_order_scrollbar = Scrollbar(current_order_frame, orient="vertical", command=current_order_listbox.yview)
        current_order_scrollbar.pack(side="right", fill="y")
        current_order_listbox.config(yscrollcommand=current_order_scrollbar.set)
        
        tk.Button(order_win, text="إضافة عنصر للطلب", command=add_item_to_current_order, font=dialog_font, height=2).pack(pady=10)

        def finalize_order():
            if not ordered_items_current_session:
                messagebox.showwarning("طلب فارغ", "الرجاء إضافة عناصر إلى الطلب أولاً.", parent=order_win)
                return

            total_cost = sum(item['item']['price'] * item['quantity'] for item in ordered_items_current_session)

            # --- New payment method selection ---
            payment_method_win = tk.Toplevel(order_win)
            payment_method_win.title("طريقة الدفع")
            payment_method_win.geometry("300x150")
            payment_method_win.transient(order_win)
            payment_method_win.grab_set()

            tk.Label(payment_method_win, text=f"إجمالي الطلب: {total_cost:.2f} ج.م\nاختر طريقة الدفع:", font=dialog_font).pack(pady=10)

            selected_payment_method = tk.StringVar()

            def choose_payment(method):
                selected_payment_method.set(method)
                payment_method_win.destroy()

            tk.Button(payment_method_win, text="نقداً", command=lambda: choose_payment("نقدي"), font=dialog_font, width=10).pack(side="left", padx=10)
            tk.Button(payment_method_win, text="دين", command=lambda: choose_payment("دين"), font=dialog_font, width=10).pack(side="right", padx=10)

            self.master.wait_window(payment_method_win) # Wait for payment method selection

            payment_method = selected_payment_method.get()

            if not payment_method: # User closed payment method window
                messagebox.showwarning("إلغاء العملية", "تم إلغاء عملية الدفع.", parent=order_win)
                return

            customer_name = None
            if payment_method == "دين":
                customer_name = simpledialog.askstring("تسجيل دين", "أدخل اسم العميل لتسجيل الدين:", parent=order_win)
                if not customer_name:
                    messagebox.showwarning("خطأ", "اسم العميل مطلوب لتسجيل الدين.", parent=order_win)
                    return # Do not finalize if customer name is not provided
                
                # Add to credit accounts
                self.add_to_credit_accounts(customer_name, total_cost, room_id="N/A", description=f"طلب {'ضيف' if order_type == 'guest' else 'موظف'} مباشر")

            # Record as a business transaction (income)
            transaction_record = {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "type": f"Order - {order_type.capitalize()}",
                "description": f"فاتورة طلب {'ضيف' if order_type == 'guest' else 'موظف'}",
                "amount": total_cost,
                "payment_method": payment_method,
                "customer_name": customer_name if customer_name else "N/A", # Add customer name for credit orders
                "items": ordered_items_current_session # Store the actual items and quantities
            }
            self.save_business_transactions(transaction_record)
            self.save_data() # Ensure all changes are saved

            if payment_method == "دين":
                messagebox.showinfo("تم تسجيل الطلب", f"تم تسجيل طلب {order_type} كدين لـ {customer_name} بإجمالي {total_cost:.2f} ج.م.", parent=order_win)
            else:
                messagebox.showinfo("تم تسجيل الطلب", f"تم تسجيل طلب {order_type} نقداً بإجمالي {total_cost:.2f} ج.م.", parent=order_win)
            
            order_win.destroy()

        tk.Button(order_win, text="تأكيد الطلب", command=finalize_order, font=dialog_font, height=2).pack(pady=5)
        tk.Button(order_win, text="إغلاق", command=order_win.destroy, font=dialog_font, height=2).pack(pady=5)


    def add_business_transaction(self):
        trans_win = tk.Toplevel(self.master)
        trans_win.title("إضافة معاملة تجارية")
        trans_win.geometry("400x300")

        dialog_font = ('Arial', 12)

        tk.Label(trans_win, text="نوع المعاملة:", font=dialog_font).pack(pady=5)
        trans_type_var = tk.StringVar(trans_win)
        trans_type_var.set("مصروف") # default value
        trans_type_options = ["مصروف", "إيراد إضافي"]
        trans_type_menu = tk.OptionMenu(trans_win, trans_type_var, *trans_type_options)
        trans_type_menu.config(font=dialog_font)
        trans_type_menu.pack(pady=5)

        tk.Label(trans_win, text="الوصف:", font=dialog_font).pack(pady=5)
        desc_entry = tk.Entry(trans_win, font=dialog_font, width=40)
        desc_entry.pack(pady=5)

        tk.Label(trans_win, text="المبلغ:", font=dialog_font).pack(pady=5)
        amount_entry = tk.Entry(trans_win, font=dialog_font, width=20)
        amount_entry.pack(pady=5)

        def save_transaction():
            trans_type = trans_type_var.get()
            description = desc_entry.get().strip()
            amount_str = amount_entry.get().strip()

            if not description or not amount_str:
                messagebox.showwarning("إدخال ناقص", "الرجاء إدخال الوصف والمبلغ.", parent=trans_win)
                return
            
            try:
                amount = float(amount_str)
                if amount <= 0:
                    messagebox.showwarning("خطأ في المبلغ", "المبلغ يجب أن يكون رقماً موجباً.", parent=trans_win)
                    return
            except ValueError:
                messagebox.showerror("خطأ في الإدخال", "الرجاء إدخال مبلغ رقمي صحيح.", parent=trans_win)
                return

            # If it's an expense, amount should be negative for internal calculations
            final_amount = -amount if trans_type == "مصروف" else amount

            new_transaction = {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "type": trans_type,
                "description": description,
                "amount": final_amount
            }
            self.general_transactions.append(new_transaction)
            self.save_data()
            messagebox.showinfo("تم الحفظ", "تم تسجيل المعاملة بنجاح.", parent=trans_win)
            trans_win.destroy()

        tk.Button(trans_win, text="حفظ المعاملة", command=save_transaction, font=dialog_font, height=2).pack(pady=10)
        tk.Button(trans_win, text="إغلاق", command=trans_win.destroy, font=dialog_font, height=2).pack(pady=5)

    def show_business_transactions(self):
        trans_history_win = tk.Toplevel(self.master)
        trans_history_win.title("سجل المعاملات التجارية")
        trans_history_win.geometry("800x600")

        tk.Label(trans_history_win, text="سجل المعاملات التجارية", font=('Arial', 18, 'bold')).pack(pady=10)

        list_frame = tk.Frame(trans_history_win)
        list_frame.pack(pady=10, padx=20, fill="both", expand=True)

        trans_listbox = Listbox(list_frame, font=('Arial', 12), height=20)
        trans_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=trans_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        trans_listbox.config(yscrollcommand=scrollbar.set)

        if not self.general_transactions:
            trans_listbox.insert(END, "لا يوجد سجل معاملات تجارية متاح.")
        else:
            for trans in reversed(self.general_transactions):
                date_time = trans.get('date', 'N/A')
                trans_type = trans.get('type', 'N/A')
                description = trans.get('description', 'N/A')
                amount = trans.get('amount', 0.0)
                room_id_info = f" (غرفة {trans['room_id']})" if 'room_id' in trans else ""
                entry_text = f"{date_time} - النوع: {trans_type} - الوصف: {description} - المبلغ: {amount:.2f} ج.م{room_id_info}"
                trans_listbox.insert(END, entry_text)

        tk.Button(trans_history_win, text="إغلاق", command=trans_history_win.destroy, font=('Arial', 14), height=2).pack(pady=10)


    def show_credit_accounts(self):
        credit_win = tk.Toplevel(self.master)
        credit_win.title("حسابات الائتمان")
        credit_win.geometry("800x600")

        tk.Label(credit_win, text="حسابات الائتمان", font=('Arial', 18, 'bold')).pack(pady=10)

        list_frame = tk.Frame(credit_win)
        list_frame.pack(pady=10, padx=20, fill="both", expand=True)

        credit_listbox = Listbox(list_frame, font=('Arial', 12), height=20)
        credit_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=credit_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        credit_listbox.config(yscrollcommand=scrollbar.set)

        if not self.credit_accounts:
            credit_listbox.insert(END, "لا توجد حسابات ائتمان.")
        else:
            for account in self.credit_accounts:
                credit_listbox.insert(END, f"العميل: {account['customer_name']} - إجمالي الدين: {account['total_credit_amount']:.2f} ج.م")

        def show_account_details():
            selected_indices = credit_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("لا يوجد اختيار", "الرجاء تحديد حساب لعرض تفاصيله.", parent=credit_win)
                return
            
            selected_idx = selected_indices[0]
            selected_account = self.credit_accounts[selected_idx]

            details_win = tk.Toplevel(credit_win)
            details_win.title(f"تفاصيل حساب {selected_account['customer_name']}")
            details_win.geometry("600x500")

            tk.Label(details_win, text=f"تفاصيل حساب {selected_account['customer_name']}", font=('Arial', 16, 'bold')).pack(pady=10)
            tk.Label(details_win, text=f"إجمالي الدين: {selected_account['total_credit_amount']:.2f} ج.م", font=('Arial', 14, 'bold'), fg="red").pack(pady=5)

            details_list_frame = tk.Frame(details_win)
            details_list_frame.pack(pady=10, padx=20, fill="both", expand=True)

            details_listbox = Listbox(details_list_frame, font=('Arial', 10), height=15)
            details_listbox.pack(side="left", fill="both", expand=True)

            details_scrollbar = Scrollbar(details_list_frame, orient="vertical", command=details_listbox.yview)
            details_scrollbar.pack(side="right", fill="y")
            details_listbox.config(yscrollcommand=details_scrollbar.set)

            if not selected_account['transactions']:
                details_listbox.insert(END, "لا توجد معاملات لهذا الحساب.")
            else:
                for trans in selected_account['transactions']:
                    date = trans.get('date', 'N/A')
                    trans_type = trans.get('type', 'N/A')
                    amount = trans.get('amount', 0.0)
                    room_id = trans.get('room_id', 'N/A')
                    description = trans.get('description', 'N/A')
                    details_listbox.insert(END, f"{date} - {trans_type}: {amount:.2f} ج.م (الغرفة: {room_id if room_id else 'N/A'}) - {description}")
            
            tk.Button(details_win, text="إغلاق", command=details_win.destroy, font=('Arial', 12), height=2).pack(pady=10)


        tk.Button(credit_win, text="عرض التفاصيل", command=show_account_details, font=('Arial', 14), height=2).pack(pady=5)
        tk.Button(credit_win, text="إغلاق", command=credit_win.destroy, font=('Arial', 14), height=2).pack(pady=5)

    def settle_credit_account(self):
        settle_win = tk.Toplevel(self.master)
        settle_win.title("تسوية حساب ائتمان")
        settle_win.geometry("500x400")

        dialog_font = ('Arial', 12)

        tk.Label(settle_win, text="اختر العميل لتسوية الحساب:", font=('Arial', 16, 'bold')).pack(pady=10)

        customer_names = [acc['customer_name'] for acc in self.credit_accounts]
        if not customer_names:
            tk.Label(settle_win, text="لا توجد حسابات ائتمان لتسويتها.", font=dialog_font).pack(pady=10)
            tk.Button(settle_win, text="إغلاق", command=settle_win.destroy, font=dialog_font, height=2).pack(pady=10)
            return

        selected_customer_var = tk.StringVar(settle_win)
        selected_customer_var.set(customer_names[0]) # default value
        customer_menu = tk.OptionMenu(settle_win, selected_customer_var, *customer_names)
        customer_menu.config(font=dialog_font)
        customer_menu.pack(pady=5)

        tk.Label(settle_win, text="المبلغ المدفوع:", font=dialog_font).pack(pady=5)
        amount_paid_entry = tk.Entry(settle_win, font=dialog_font, width=20)
        amount_paid_entry.pack(pady=5)

        def process_settlement():
            customer_name = selected_customer_var.get()
            amount_str = amount_paid_entry.get().strip()

            if not amount_str:
                messagebox.showwarning("إدخال ناقص", "الرجاء إدخال المبلغ المدفوع.", parent=settle_win)
                return
            
            try:
                paid_amount = float(amount_str)
                if paid_amount <= 0:
                    messagebox.showwarning("خطأ في المبلغ", "المبلغ المدفوع يجب أن يكون رقماً موجباً.", parent=settle_win)
                    return
            except ValueError:
                messagebox.showerror("خطأ في الإدخال", "الرجاء إدخال مبلغ رقمي صحيح.", parent=settle_win)
                return

            target_account = None
            for account in self.credit_accounts:
                if account['customer_name'] == customer_name:
                    target_account = account
                    break
            
            if not target_account:
                messagebox.showerror("خطأ", "الحساب غير موجود.", parent=settle_win)
                return
            
            if paid_amount > target_account['total_credit_amount']:
                confirm = messagebox.askyesno("مبلغ زائد", f"المبلغ المدفوع {paid_amount:.2f} ج.م أكبر من إجمالي الدين {target_account['total_credit_amount']:.2f} ج.م. هل تريد تسجيل المبلغ الزائد كإيراد إضافي؟", parent=settle_win)
                if not confirm:
                    return
                # If confirmed, the excess will be treated as income below

            # Update credit account
            old_credit = target_account['total_credit_amount']
            target_account['total_credit_amount'] -= paid_amount
            if target_account['total_credit_amount'] < 0:
                target_account['total_credit_amount'] = 0 # Ensure it doesn't go negative

            target_account['transactions'].append({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "type": "تسوية دين",
                "amount": -paid_amount, # Negative to indicate payment
                "description": f"تسوية دين من {customer_name}"
            })
            self.save_credit_accounts()

            # Record as general business transaction (income)
            transaction_record = {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "type": "إيراد من تسوية دين",
                "description": f"تسوية دين العميل: {customer_name}",
                "amount": paid_amount,
                "payment_method": "نقدي" # Assume cash payment for settlement
            }
            self.save_business_transactions(transaction_record)

            messagebox.showinfo("تمت التسوية", f"تمت تسوية حساب {customer_name} بمبلغ {paid_amount:.2f} ج.م. الرصيد المتبقي: {target_account['total_credit_amount']:.2f} ج.م.", parent=settle_win)
            
            # If the account is now zero, remove it from the list
            if target_account['total_credit_amount'] <= 0.01: # Small tolerance for float
                self.credit_accounts = [acc for acc in self.credit_accounts if acc['customer_name'] != customer_name]
                self.save_credit_accounts() # Save changes to account list

            settle_win.destroy()
            self.show_credit_accounts() # Refresh the credit accounts display

        tk.Button(settle_win, text="تسوية", command=process_settlement, font=dialog_font, height=2).pack(pady=10)
        tk.Button(settle_win, text="إغلاق", command=settle_win.destroy, font=dialog_font, height=2).pack(pady=5)

    def generate_report_window(self, report_type):
        report_win = tk.Toplevel(self.master)
        report_win.title("تقرير عام" if report_type == "general" else "تقرير طلبات (ضيوف/موظفين)")
        report_win.geometry("800x700")

        tk.Label(report_win, text="حدد الفترة الزمنية للتقرير:", font=('Arial', 14, 'bold')).pack(pady=10)

        # Date input fields
        date_frame = tk.Frame(report_win)
        date_frame.pack(pady=5)

        tk.Label(date_frame, text="من تاريخ (YYYY-MM-DD):", font=('Arial', 12)).grid(row=0, column=0, padx=5)
        from_date_entry = tk.Entry(date_frame, font=('Arial', 12))
        from_date_entry.grid(row=0, column=1, padx=5)
        from_date_entry.insert(0, datetime.now().strftime("%Y-%m-01")) # Default to start of current month

        tk.Label(date_frame, text="إلى تاريخ (YYYY-MM-DD):", font=('Arial', 12)).grid(row=1, column=0, padx=5)
        to_date_entry = tk.Entry(date_frame, font=('Arial', 12))
        to_date_entry.grid(row=1, column=1, padx=5)
        to_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d")) # Default to current date

        report_text_area = tk.Text(report_win, font=('Arial', 12), wrap="word", height=25)
        report_text_area.pack(pady=10, padx=20, fill="both", expand=True)
        report_text_area.insert(END, "الرجاء تحديد نطاق التاريخ والضغط على 'توليد التقرير'.")
        report_text_area.config(state=tk.DISABLED) # Make it read-only

        def generate_report():
            report_text_area.config(state=tk.NORMAL)
            report_text_area.delete(1.0, END)
            
            from_date_str = from_date_entry.get()
            to_date_str = to_date_entry.get()

            try:
                from_date = datetime.strptime(from_date_str, "%Y-%m-%d")
                # Include the whole day for to_date
                to_date = datetime.strptime(to_date_str, "%Y-%m-%d") + timedelta(days=1) - timedelta(microseconds=1)
            except ValueError:
                messagebox.showerror("خطأ في التاريخ", "صيغة التاريخ غير صحيحة. الرجاء استخدام YYYY-MM-DD.", parent=report_win)
                report_text_area.config(state=tk.DISABLED)
                return

            if from_date > to_date:
                messagebox.showwarning("تاريخ غير صالح", "تاريخ 'من' يجب أن يكون قبل أو يساوي تاريخ 'إلى'.", parent=report_win)
                report_text_area.config(state=tk.DISABLED)
                return
            
            if report_type == "general":
                self._generate_general_report(from_date, to_date, report_text_area)
            elif report_type == "guest_staff":
                self._generate_guest_staff_orders_report(from_date, to_date, report_text_area)

            report_text_area.config(state=tk.DISABLED)


        tk.Button(report_win, text="توليد التقرير", command=generate_report, font=('Arial', 14), height=2).pack(pady=10)
        tk.Button(report_win, text="إغلاق", command=report_win.destroy, font=('Arial', 14), height=2).pack(pady=5)

    def _generate_general_report(self, from_date, to_date, text_widget):
        text_widget.insert(END, f"--- تقرير عام للفترة من {from_date.strftime('%Y-%m-%d')} إلى {to_date.strftime('%Y-%m-%d')} ---\n\n")

        total_room_income = 0.0
        total_cafe_orders_income = 0.0
        total_other_income = 0.0
        total_expenses = 0.0
        total_credit_settlement_income = 0.0

        text_widget.insert(END, "تفاصيل فواتير الغرف:\n")
        room_bills_found = False
        for bill in self.bill_history:
            bill_date = datetime.strptime(bill['date'], "%Y-%m-%d %H:%M:%S")
            if from_date <= bill_date <= to_date:
                room_bills_found = True
                room_cost = bill.get('room_cost', 0.0)
                orders_bill = bill.get('orders_bill', 0.0)
                total_bill = bill.get('total_bill', 0.0)
                paid_amount = bill.get('paid_amount', 0.0)
                remaining_credit = bill.get('remaining_credit', 0.0)

                total_room_income += room_cost
                total_cafe_orders_income += orders_bill
                total_other_income += (paid_amount - room_cost - orders_bill) if (paid_amount - room_cost - orders_bill) > 0 else 0 # Capture any excess payment
                total_credit_settlement_income += remaining_credit if remaining_credit > 0 else 0 # This should be handled in general transactions, but good to track here too.

                text_widget.insert(END, f"  - فاتورة الغرفة {bill['room_id']} بتاريخ {bill['date']}:\n")
                text_widget.insert(END, f"    - تكلفة الغرفة: {room_cost:.2f} ج.م\n")
                text_widget.insert(END, f"    - طلبات الكافيه: {orders_bill:.2f} ج.م\n")
                text_widget.insert(END, f"    - الإجمالي: {total_bill:.2f} ج.م - المدفوع: {paid_amount:.2f} ج.م - دين: {remaining_credit:.2f} ج.م\n")
        if not room_bills_found:
            text_widget.insert(END, "  لا توجد فواتير غرف في هذه الفترة.\n")
        text_widget.insert(END, f"\nإجمالي إيراد الغرف (بدون طلبات الكافيه): {total_room_income:.2f} ج.م\n")
        text_widget.insert(END, f"إجمالي إيراد طلبات الكافيه للغرف: {total_cafe_orders_income:.2f} ج.م\n\n")


        text_widget.insert(END, "تفاصيل المعاملات التجارية العامة (مصروفات وإيرادات أخرى):\n")
        general_transactions_found = False
        for trans in self.general_transactions:
            trans_date = datetime.strptime(trans['date'], "%Y-%m-%d %H:%M:%S")
            if from_date <= trans_date <= to_date:
                general_transactions_found = True
                amount = trans.get('amount', 0.0)
                if trans['type'] == "مصروف":
                    total_expenses += abs(amount)
                    text_widget.insert(END, f"  - مصروف: {trans['description']} - {abs(amount):.2f} ج.م (بتاريخ {trans['date']})\n")
                elif trans['type'] == "إيراد إضافي":
                    total_other_income += amount
                    text_widget.insert(END, f"  - إيراد إضافي: {trans['description']} - {amount:.2f} ج.م (بتاريخ {trans['date']})\n")
                elif "Order" in trans['type'] and trans['amount'] > 0: # Guest/staff orders (now can be cash or credit)
                    if trans['payment_method'] == "نقدي": # Only count cash orders here for income
                        total_cafe_orders_income += trans['amount']
                        text_widget.insert(END, f"  - {trans['type']} (نقدي) - {trans['description']} - {trans['amount']:.2f} ج.م (بتاريخ {trans['date']})\n")
                    elif trans['payment_method'] == "دين":
                        # Credit orders are not direct income, they are recorded in credit accounts
                        text_widget.insert(END, f"  - {trans['type']} (دين لـ {trans.get('customer_name', 'N/A')}) - {trans['description']} - {trans['amount']:.2f} ج.م (بتاريخ {trans['date']})\n")
                elif trans['type'] == "إيراد من تسوية دين" and trans['amount'] > 0:
                    total_credit_settlement_income += trans['amount']
                    text_widget.insert(END, f"  - إيراد من تسوية دين: {trans['description']} - {trans['amount']:.2f} ج.م (بتاريخ {trans['date']})\n")

        if not general_transactions_found:
            text_widget.insert(END, "  لا توجد معاملات تجارية عامة في هذه الفترة.\n")
        
        text_widget.insert(END, f"\nإجمالي المصروفات: {total_expenses:.2f} ج.م\n")
        text_widget.insert(END, f"إجمالي الإيرادات الإضافية (غير الغرف والكافيه): {total_other_income:.2f} ج.م\n")
        text_widget.insert(END, f"إجمالي إيراد تسوية الديون: {total_credit_settlement_income:.2f} ج.م\n\n")

        net_income = (total_room_income + total_cafe_orders_income + total_other_income + total_credit_settlement_income) - total_expenses
        text_widget.insert(END, f"--- الملخص المالي للفترة ---\n")
        text_widget.insert(END, f"إجمالي الإيرادات الكلية: {(total_room_income + total_cafe_orders_income + total_other_income + total_credit_settlement_income):.2f} ج.م\n")
        text_widget.insert(END, f"صافي الربح/الخسارة: {net_income:.2f} ج.م\n")


    def _generate_guest_staff_orders_report(self, from_date, to_date, text_widget):
        text_widget.insert(END, f"--- تقرير طلبات الضيوف والموظفين للفترة من {from_date.strftime('%Y-%m-%d')} إلى {to_date.strftime('%Y-%m-%d')} ---\n\n")

        guest_orders_total = 0.0
        staff_orders_total = 0.0
        guest_orders_count = 0
        staff_orders_count = 0
        
        # Dictionary to aggregate item sales
        item_sales_summary = {}

        orders_found = False
        for trans in self.general_transactions:
            trans_date = datetime.strptime(trans['date'], "%Y-%m-%d %H:%M:%S")
            if from_date <= trans_date <= to_date:
                if "Order - Guest" in trans['type']:
                    orders_found = True
                    guest_orders_count += 1
                    amount = trans.get('amount', 0.0)
                    payment_method = trans.get('payment_method', 'N/A')
                    customer_name = trans.get('customer_name', 'N/A')

                    guest_orders_total += amount
                    text_widget.insert(END, f"  - طلب ضيف بتاريخ {trans['date']}: {amount:.2f} ج.م (الدفع: {payment_method}")
                    if payment_method == "دين":
                        text_widget.insert(END, f" لـ {customer_name}")
                    text_widget.insert(END, ")\n")
                    
                    if 'items' in trans:
                        for item_entry in trans['items']:
                            item_name = item_entry['item']['name']
                            quantity = item_entry['quantity']
                            item_sales_summary[item_name] = item_sales_summary.get(item_name, 0) + quantity

                elif "Order - Staff" in trans['type']:
                    orders_found = True
                    staff_orders_count += 1
                    amount = trans.get('amount', 0.0)
                    payment_method = trans.get('payment_method', 'N/A')
                    customer_name = trans.get('customer_name', 'N/A')
                    
                    staff_orders_total += amount
                    text_widget.insert(END, f"  - طلب موظف بتاريخ {trans['date']}: {amount:.2f} ج.م (الدفع: {payment_method}")
                    if payment_method == "دين":
                        text_widget.insert(END, f" لـ {customer_name}")
                    text_widget.insert(END, ")\n")
                    
                    if 'items' in trans:
                        for item_entry in trans['items']:
                            item_name = item_entry['item']['name']
                            quantity = item_entry['quantity']
                            item_sales_summary[item_name] = item_sales_summary.get(item_name, 0) + quantity
        
        if not orders_found:
            text_widget.insert(END, "  لا توجد طلبات ضيوف أو موظفين في هذه الفترة.\n")
        
        text_widget.insert(END, f"\n--- ملخص الطلبات ---\n")
        text_widget.insert(END, f"إجمالي إيراد طلبات الضيوف: {guest_orders_total:.2f} ج.م ({guest_orders_count} طلب)\n")
        text_widget.insert(END, f"إجمالي إيراد طلبات الموظفين: {staff_orders_total:.2f} ج.م ({staff_orders_count} طلب)\n")
        text_widget.insert(END, f"الإجمالي الكلي لطلبات الضيوف والموظفين: {(guest_orders_total + staff_orders_total):.2f} ج.م\n\n")

        text_widget.insert(END, "--- ملخص مبيعات العناصر في طلبات الضيوف والموظفين ---\n")
        if item_sales_summary:
            for item, quantity in item_sales_summary.items():
                text_widget.insert(END, f"  - {item}: {quantity} وحدة مباعة\n")
        else:
            text_widget.insert(END, "  لا توجد عناصر مباعة في طلبات الضيوف والموظفين في هذه الفترة.\n")


    def manage_room_rates(self):
        """Allows managing hourly rates for specific rooms."""
        rates_win = tk.Toplevel(self.master)
        rates_win.title("إدارة أسعار الغرف")
        rates_win.geometry("500x500")
        dialog_font = ('Arial', 12)

        tk.Label(rates_win, text="تحديد أسعار الغرف", font=('Arial', 18, 'bold')).pack(pady=10)

        # Select Room
        tk.Label(rates_win, text="اختر الغرفة:", font=dialog_font).pack(pady=5)
        room_ids = [str(room.room_id) for room in self.rooms]
        if not room_ids:
            tk.Label(rates_win, text="لا توجد غرف متاحة.", font=dialog_font).pack(pady=10)
            tk.Button(rates_win, text="إغلاق", command=rates_win.destroy, font=dialog_font, height=2).pack(pady=10)
            return

        selected_room_var = tk.StringVar(rates_win)
        selected_room_var.set(room_ids[0]) # default to first room
        room_menu = tk.OptionMenu(rates_win, selected_room_var, *room_ids)
        room_menu.config(font=dialog_font)
        room_menu.pack(pady=5)

        # Rate Entry Fields
        tk.Label(rates_win, text="سعر الساعة (حالة 1):", font=dialog_font).pack(pady=5)
        rate1_entry = tk.Entry(rates_win, font=dialog_font, width=20)
        rate1_entry.pack(pady=5)

        tk.Label(rates_win, text="سعر الساعة (حالة 2):", font=dialog_font).pack(pady=5)
        rate2_entry = tk.Entry(rates_win, font=dialog_font, width=20)
        rate2_entry.pack(pady=5)

        def update_entries_with_current_rates(*args):
            # This function is called when a new room is selected
            selected_id = int(selected_room_var.get())
            current_room = next((r for r in self.rooms if r.room_id == selected_id), None)
            if current_room:
                rate1_entry.delete(0, END)
                rate1_entry.insert(0, f"{current_room.hourly_rate_state1:.2f}")
                rate2_entry.delete(0, END)
                rate2_entry.insert(0, f"{current_room.hourly_rate_state2:.2f}")
            else:
                rate1_entry.delete(0, END)
                rate2_entry.delete(0, END)
        
        selected_room_var.trace_add("write", update_entries_with_current_rates)
        update_entries_with_current_rates() # Initial call to populate with first room's rates

        def save_rates():
            selected_id = int(selected_room_var.get())
            room = next((r for r in self.rooms if r.room_id == selected_id), None)
            if not room:
                messagebox.showerror("خطأ", "الغرفة المحددة غير موجودة.", parent=rates_win)
                return

            try:
                new_rate1 = float(rate1_entry.get())
                new_rate2 = float(rate2_entry.get())

                if new_rate1 <= 0 or new_rate2 <= 0:
                    messagebox.showerror("خطأ في السعر", "يجب أن تكون الأسعار أرقاماً موجبة.", parent=rates_win)
                    return

                room.hourly_rate_state1 = new_rate1
                room.hourly_rate_state2 = new_rate2
                self.save_data()
                messagebox.showinfo("تم الحفظ", f"تم تحديث أسعار الغرفة {room.room_id} بنجاح.", parent=rates_win)
                # Refresh main window room buttons
                self.update_all_room_buttons_periodically()
                # Close this window
                rates_win.destroy()

            except ValueError:
                messagebox.showerror("خطأ في الإدخال", "الرجاء إدخال قيم رقمية صحيحة للأسعار.", parent=rates_win)
            
        tk.Button(rates_win, text="حفظ الأسعار", command=save_rates, font=dialog_font, height=2).pack(pady=10)
        tk.Button(rates_win, text="إغلاق", command=rates_win.destroy, font=dialog_font, height=2).pack(pady=5)
        
    # وظيفة تقرير المخزون الجديدة
    def generate_stock_report_window(self):
        report_win = tk.Toplevel(self.master)
        report_win.title("تقرير المخزون")
        report_win.geometry("800x600")

        tk.Label(report_win, text="تقرير المخزون", font=('Arial', 18, 'bold')).pack(pady=10)

        # Frame for Listbox
        list_frame = tk.Frame(report_win)
        list_frame.pack(pady=10, padx=20, fill="both", expand=True)

        report_listbox = Listbox(list_frame, font=('Arial', 12), height=20)
        report_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(list_frame, orient="vertical", command=report_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        report_listbox.config(yscrollcommand=scrollbar.set)

        # عرض المخزون الحالي
        report_listbox.insert(END, "===== المخزون الحالي =====")
        for item in self.menu_items:
            report_listbox.insert(END, f"{item['name']}: {item['quantity']} وحدة متبقية")
        report_listbox.insert(END, "\n")

        # عرض حركة المخزون
        report_listbox.insert(END, "===== حركة المخزون =====")
        if not self.stock_transactions:
            report_listbox.insert(END, "لا توجد حركة مخزون مسجلة.")
        else:
            # عرض آخر 50 حركة (يمكن تعديل العدد)
            for trans in self.stock_transactions[-50:]:
                change_sign = "+" if trans['change'] > 0 else ""
                report_listbox.insert(END, f"{trans['date']}: {trans['item']} - التغير: {change_sign}{trans['change']} - الوجهة: {trans['destination']} - المتبقي: {trans['remaining']}")

        tk.Button(report_win, text="إغلاق", command=report_win.destroy, font=('Arial', 14), height=2).pack(pady=10)


# This block ensures the application runs when the script is executed
if __name__ == "__main__":
    root = tk.Tk()
    root.attributes('-fullscreen', True) # Add this line for fullscreen
    app = PSRoomManager(root)
    
    # Register the save_data method to be called when the window is closed
    def on_closing():
        if messagebox.askokcancel("الخروج", "هل أنت متأكد أنك تريد الخروج؟ سيتم حفظ البيانات.", parent=root):
            app.save_data()
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing) # Intercept window close button
    root.mainloop()