from tkinter import *
from tkinter import messagebox
from tkinter import ttk
import datetime
import platform
import threading
import json
import os

if platform.system() == "Windows":
    import winsound
else:
    import os

time_format_24h = True
alarms = []
alarm_file = "alarms.json"
last_hour = -1

enable_hourly_chime = False

alarm_tree = None
edit_window = None
current_edit_index = None

def get_time():
    now = datetime.datetime.now()
    global time_format_24h
    
    if time_format_24h:
        current_time = now.strftime("%H:%M:%S")
    else:
        current_time = now.strftime("%I:%M:%S %p")
    
    current_date = now.strftime("%Y-%m-%d")
    return current_time, current_date

def get_time_24h():
    now = datetime.datetime.now()
    return now.strftime("%H:%M")

def get_current_hour():
    now = datetime.datetime.now()
    return now.hour

def update_clock():
    current_time, current_date = get_time()
    time_label.config(text=current_time)
    date_label.config(text=current_date)
    root.after(1000, update_clock)

def toggle_time_format():
    global time_format_24h
    time_format_24h = not time_format_24h
    
    if time_format_24h:
        format_btn.config(text="切换到12小时制")
        format_label.config(text="当前格式: 24小时制")
        alarm_label.config(text="时间 (HH:MM):")
    else:
        format_btn.config(text="切换到24小时制")
        format_label.config(text="当前格式: 12小时制")
        alarm_label.config(text="时间 (HH:MM 或 HH:MM AM/PM):")
    
    update_alarm_list()

def check_alarms():
    global last_hour, enable_hourly_chime
    
    current_time_24h = get_time_24h()
    current_hour = get_current_hour()
    
    if enable_hourly_chime and current_hour != last_hour:
        now = datetime.datetime.now()
        if now.minute == 0:
            last_hour = current_hour
            speak_hourly_chime(current_hour)
    
    for alarm in alarms:
        if not alarm.get('enabled', True):
            continue
        
        alarm_time = alarm['time']
        snooze_time = alarm.get('snooze_time')
        
        if snooze_time:
            if current_time_24h == snooze_time:
                trigger_alarm(alarm, is_snooze=True)
                alarm['snooze_time'] = None
                save_alarms()
                update_alarm_list()
        else:
            if current_time_24h == alarm_time:
                trigger_alarm(alarm, is_snooze=False)
    
    root.after(1000, check_alarms)

def trigger_alarm(alarm, is_snooze=False):
    alarm_time = alarm['time']
    message = alarm.get('message', '')
    
    if is_snooze:
        title = "贪睡提醒"
        msg = f"贪睡时间到！\n原闹钟时间: {format_time_for_display(alarm_time)}"
    else:
        title = "闹钟"
        msg = f"闹钟响铃\n时间: {format_time_for_display(alarm_time)}"
    
    if message:
        msg += f"\n\n播报消息:\n{message}"
    
    sound_thread = threading.Thread(target=play_sound)
    sound_thread.start()
    
    show_alarm_window(alarm, title, msg)

def show_alarm_window(alarm, title, message):
    alarm_window = Toplevel(root)
    alarm_window.title(title)
    alarm_window.geometry("420x280")
    alarm_window.resizable(False, False)
    alarm_window.attributes('-topmost', True)
    
    alarm_window.update_idletasks()
    width = alarm_window.winfo_width()
    height = alarm_window.winfo_height()
    x = (alarm_window.winfo_screenwidth() // 2) - (width // 2)
    y = (alarm_window.winfo_screenheight() // 2) - (height // 2)
    alarm_window.geometry('{}x{}+{}+{}'.format(width, height, x, y))
    
    title_frame = Frame(alarm_window, bg="#FF6B6B")
    title_frame.pack(fill=X, pady=(0, 10))
    
    title_label = Label(title_frame, text="⏰ " + title, font=("Arial", 16, "bold"), 
                       bg="#FF6B6B", fg="white", pady=10)
    title_label.pack()
    
    msg_label = Label(alarm_window, text=message, font=("Arial", 12), 
                      wraplength=380, justify=CENTER)
    msg_label.pack(pady=15, padx=20)
    
    snooze_frame = Frame(alarm_window)
    snooze_frame.pack(pady=10)
    
    Label(snooze_frame, text="贪睡时间:", font=("Arial", 10)).pack(side=LEFT, padx=5)
    
    snooze_var = StringVar(value="5")
    snooze_options = ["1", "5", "10", "15", "30"]
    snooze_menu = ttk.Combobox(snooze_frame, textvariable=snooze_var, 
                                 values=snooze_options, width=5, state="readonly", font=("Arial", 10))
    snooze_menu.pack(side=LEFT, padx=5)
    Label(snooze_frame, text="分钟", font=("Arial", 10)).pack(side=LEFT)
    
    btn_frame = Frame(alarm_window)
    btn_frame.pack(pady=15)
    
    def snooze():
        minutes = int(snooze_var.get())
        set_snooze(alarm, minutes)
        alarm_window.destroy()
    
    def dismiss():
        if alarm in alarms:
            alarms.remove(alarm)
            update_alarm_list()
            save_alarms()
        alarm_window.destroy()
    
    snooze_btn = Button(btn_frame, text=f"😴 贪睡 {snooze_var.get()} 分钟", 
                         command=snooze, font=("Arial", 11, "bold"), 
                         width=16, bg="#FFD93D", fg="#333")
    snooze_btn.pack(side=LEFT, padx=15)
    
    dismiss_btn = Button(btn_frame, text="✕ 关闭", command=dismiss, 
                          font=("Arial", 11, "bold"), 
                          width=12, bg="#6BCB77", fg="white")
    dismiss_btn.pack(side=LEFT, padx=15)
    
    threading.Thread(target=speak_alarm_message, args=(alarm,)).start()

def set_snooze(alarm, minutes):
    now = datetime.datetime.now()
    snooze_time = now + datetime.timedelta(minutes=minutes)
    alarm['snooze_time'] = snooze_time.strftime("%H:%M")
    save_alarms()
    update_alarm_list()
    messagebox.showinfo("贪睡已设置", f"将在 {minutes} 分钟后再次提醒")

def play_sound():
    if platform.system() == "Windows":
        for _ in range(3):
            winsound.Beep(800, 500)
            winsound.Beep(1000, 500)
    else:
        os.system('say "Alarm ringing!"')

def speak_hourly_chime(hour):
    if time_format_24h:
        time_str = f"{hour}点整"
    else:
        if hour == 0:
            time_str = "午夜12点整"
        elif hour < 12:
            time_str = f"上午{hour}点整"
        elif hour == 12:
            time_str = "中午12点整"
        else:
            time_str = f"下午{hour - 12}点整"
    
    message = f"现在是{time_str}"
    speak_text(message)

def speak_alarm_message(alarm):
    alarm_time = alarm['time']
    custom_message = alarm.get('message', '')
    
    hour, minute = map(int, alarm_time.split(':'))
    
    if time_format_24h:
        if minute == 0:
            time_str = f"{hour}点整"
        else:
            time_str = f"{hour}点{minute}分"
    else:
        if hour == 0:
            period = "午夜"
            display_hour = 12
        elif hour < 12:
            period = "上午"
            display_hour = hour
        elif hour == 12:
            period = "中午"
            display_hour = 12
        else:
            period = "下午"
            display_hour = hour - 12
        
        if minute == 0:
            time_str = f"{period}{display_hour}点整"
        else:
            time_str = f"{period}{display_hour}点{minute}分"
    
    message = f"现在是{time_str}，时间到了！"
    if custom_message:
        message += f" {custom_message}"
    
    speak_text(message)

def speak_text(text):
    if platform.system() == "Windows":
        try:
            import comtypes.client
            voice = comtypes.client.CreateObject("SAPI.SpVoice")
            voice.Speak(text)
        except ImportError:
            winsound.Beep(1000, 1000)
    elif platform.system() == "Darwin":
        os.system(f'say "{text}"')
    else:
        os.system(f'espeak "{text}" 2>/dev/null || spd-say "{text}" 2>/dev/null')

def parse_time_input(time_str):
    time_str = time_str.strip().upper()
    
    try:
        parsed = datetime.datetime.strptime(time_str, "%H:%M")
        return parsed.strftime("%H:%M")
    except ValueError:
        pass
    
    try:
        parsed = datetime.datetime.strptime(time_str, "%I:%M")
        return parsed.strftime("%H:%M")
    except ValueError:
        pass
    
    formats = ["%I:%M %p", "%I:%M%p", "%H:%M"]
    for fmt in formats:
        try:
            parsed = datetime.datetime.strptime(time_str, fmt)
            return parsed.strftime("%H:%M")
        except ValueError:
            continue
    
    raise ValueError(f"Invalid time format: {time_str}")

def format_time_for_display(time_24h):
    global time_format_24h
    
    parsed = datetime.datetime.strptime(time_24h, "%H:%M")
    
    if time_format_24h:
        return parsed.strftime("%H:%M")
    else:
        return parsed.strftime("%I:%M %p")

def set_alarm():
    alarm_time_str = alarm_entry.get().strip()
    alarm_message = alarm_message_entry.get().strip()
    
    if not alarm_time_str:
        messagebox.showerror("错误", "请输入闹钟时间")
        return
    
    try:
        alarm_time_24h = parse_time_input(alarm_time_str)
        
        existing_times = [a['time'] for a in alarms]
        if alarm_time_24h in existing_times:
            messagebox.showwarning("重复闹钟", "该时间的闹钟已存在")
            return
        
        new_alarm = {
            'time': alarm_time_24h,
            'enabled': True,
            'snooze_time': None,
            'message': alarm_message
        }
        
        alarms.append(new_alarm)
        alarms.sort(key=lambda x: x['time'])
        
        update_alarm_list()
        save_alarms()
        
        alarm_entry.delete(0, END)
        alarm_message_entry.delete(0, END)
        
        display_time = format_time_for_display(alarm_time_24h)
        messagebox.showinfo("成功", f"闹钟已设置: {display_time}")
        
    except ValueError as e:
        messagebox.showerror("时间格式错误", 
                           "请输入有效的时间格式:\n"
                           "24小时制: HH:MM (例如 14:30)\n"
                           "12小时制: HH:MM AM/PM (例如 2:30 PM)")

def delete_alarm():
    selection = alarm_tree.selection()
    if not selection:
        messagebox.showwarning("未选择", "请先选择要删除的闹钟")
        return
    
    for item in selection:
        index = alarm_tree.index(item)
        if 0 <= index < len(alarms):
            deleted_alarm = alarms.pop(index)
            display_time = format_time_for_display(deleted_alarm['time'])
            messagebox.showinfo("已删除", f"闹钟已删除: {display_time}")
    
    update_alarm_list()
    save_alarms()

def toggle_alarm_enabled_by_index(index):
    if 0 <= index < len(alarms):
        alarm = alarms[index]
        alarm['enabled'] = not alarm.get('enabled', True)
        update_alarm_list()
        save_alarms()

def on_right_click(event):
    row_id = alarm_tree.identify_row(event.y)
    if row_id:
        if alarm_tree.selection() != (row_id,):
            alarm_tree.selection_set(row_id)
        try:
            index = int(row_id)
            toggle_alarm_enabled_by_index(index)
        except ValueError:
            pass

def show_inline_edit(event=None):
    global edit_window, current_edit_index
    
    selection = alarm_tree.selection()
    if not selection:
        messagebox.showwarning("未选择", "请先选择要编辑的闹钟")
        return
    
    item = selection[0]
    try:
        index = int(item)
    except ValueError:
        return
    
    if index < 0 or index >= len(alarms):
        return
    
    if edit_window is not None and edit_window.winfo_exists():
        edit_window.destroy()
    
    current_edit_index = index
    alarm = alarms[index]
    
    edit_window = Toplevel(root)
    edit_window.title("编辑闹钟")
    edit_window.geometry("380x220")
    edit_window.resizable(False, False)
    edit_window.transient(root)
    edit_window.grab_set()
    
    edit_window.update_idletasks()
    ew_width = edit_window.winfo_width()
    ew_height = edit_window.winfo_height()
    
    root.update_idletasks()
    root_x = root.winfo_rootx()
    root_y = root.winfo_rooty()
    root_w = root.winfo_width()
    root_h = root.winfo_height()
    
    pos_x = root_x + (root_w - ew_width) // 2
    pos_y = root_y + (root_h - ew_height) // 2
    
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    
    if pos_x < 0:
        pos_x = 10
    if pos_y < 0:
        pos_y = 10
    if pos_x + ew_width > screen_width:
        pos_x = screen_width - ew_width - 10
    if pos_y + ew_height > screen_height:
        pos_y = screen_height - ew_height - 10
    
    edit_window.geometry(f"+{pos_x}+{pos_y}")
    
    main_frame = Frame(edit_window, padx=20, pady=15)
    main_frame.pack(fill=BOTH, expand=True)
    
    title_label = Label(main_frame, text="编辑闹钟", font=("Arial", 14, "bold"), fg="#2C3E50")
    title_label.pack(pady=(0, 15))
    
    time_frame = Frame(main_frame)
    time_frame.pack(fill=X, pady=5)
    Label(time_frame, text="闹钟时间:", font=("Arial", 10), width=10, anchor=W).pack(side=LEFT)
    edit_time_entry = Entry(time_frame, font=("Arial", 11), width=20)
    edit_time_entry.pack(side=LEFT, padx=10)
    edit_time_entry.insert(0, format_time_for_display(alarm['time']))
    
    msg_frame = Frame(main_frame)
    msg_frame.pack(fill=X, pady=5)
    Label(msg_frame, text="播报消息:", font=("Arial", 10), width=10, anchor=W).pack(side=LEFT)
    edit_msg_entry = Entry(msg_frame, font=("Arial", 11), width=30)
    edit_msg_entry.pack(side=LEFT, padx=10)
    edit_msg_entry.insert(0, alarm.get('message', ''))
    
    enabled_var = BooleanVar(value=alarm.get('enabled', True))
    enabled_check = Checkbutton(main_frame, text="启用此闹钟", variable=enabled_var, 
                                 font=("Arial", 10))
    enabled_check.pack(pady=10, anchor=W)
    
    btn_frame = Frame(main_frame)
    btn_frame.pack(pady=15)
    
    def save_edit():
        global current_edit_index, edit_window
        
        new_time_str = edit_time_entry.get().strip()
        new_message = edit_msg_entry.get().strip()
        new_enabled = enabled_var.get()
        
        if current_edit_index is None or current_edit_index >= len(alarms):
            edit_window.grab_release()
            edit_window.destroy()
            edit_window = None
            current_edit_index = None
            return
        
        try:
            new_time_24h = parse_time_input(new_time_str)
            
            for i, a in enumerate(alarms):
                if i != current_edit_index and a['time'] == new_time_24h:
                    messagebox.showwarning("重复闹钟", "该时间的闹钟已存在")
                    return
            
            alarms[current_edit_index]['time'] = new_time_24h
            alarms[current_edit_index]['message'] = new_message
            alarms[current_edit_index]['enabled'] = new_enabled
            alarms[current_edit_index]['snooze_time'] = None
            
            alarms.sort(key=lambda x: x['time'])
            update_alarm_list()
            save_alarms()
            
            edit_window.grab_release()
            edit_window.destroy()
            edit_window = None
            current_edit_index = None
            
            messagebox.showinfo("成功", "闹钟已更新")
            
        except ValueError:
            messagebox.showerror("时间格式错误", "请输入有效的时间格式")
    
    def cancel_edit():
        global edit_window, current_edit_index
        edit_window.grab_release()
        edit_window.destroy()
        edit_window = None
        current_edit_index = None
    
    save_btn = Button(btn_frame, text="保存", command=save_edit, 
                      font=("Arial", 11, "bold"), bg="#4CAF50", fg="white", 
                      width=12, padx=10, pady=5)
    save_btn.pack(side=LEFT, padx=20)
    
    cancel_btn = Button(btn_frame, text="取消", command=cancel_edit, 
                        font=("Arial", 11), bg="#95A5A6", fg="white", 
                        width=12, padx=10, pady=5)
    cancel_btn.pack(side=LEFT, padx=20)
    
    edit_time_entry.focus_set()
    
    edit_window.bind("<Return>", lambda e: save_edit())
    edit_window.bind("<Escape>", lambda e: cancel_edit())
    edit_time_entry.bind("<Return>", lambda e: save_edit())
    edit_time_entry.bind("<Escape>", lambda e: cancel_edit())
    edit_msg_entry.bind("<Return>", lambda e: save_edit())
    edit_msg_entry.bind("<Escape>", lambda e: cancel_edit())
    
    def on_closing():
        global edit_window, current_edit_index
        edit_window.grab_release()
        edit_window.destroy()
        edit_window = None
        current_edit_index = None
    
    edit_window.protocol("WM_DELETE_WINDOW", on_closing)

def update_alarm_list():
    global alarm_tree
    
    for item in alarm_tree.get_children():
        alarm_tree.delete(item)
    
    for i, alarm in enumerate(alarms):
        time_24h = alarm['time']
        display_time = format_time_for_display(time_24h)
        enabled = alarm.get('enabled', True)
        message = alarm.get('message', '')
        snooze = alarm.get('snooze_time')
        
        status_icon = "✓" if enabled else "✗"
        
        if snooze:
            snooze_display = format_time_for_display(snooze)
            extra_info = f"[贪睡至: {snooze_display}]"
        else:
            extra_info = ""
        
        display_msg = message if message else "（无消息）"
        
        values = (status_icon, display_time, display_msg, extra_info)
        
        item_id = alarm_tree.insert("", END, iid=str(i), values=values)
        
        if snooze:
            alarm_tree.tag_configure('snooze', background='#FFF3CD')
            alarm_tree.item(item_id, tags=('snooze',))
        elif not enabled:
            alarm_tree.tag_configure('disabled', foreground='gray')
            alarm_tree.item(item_id, tags=('disabled',))
        else:
            if i % 2 == 0:
                alarm_tree.tag_configure('even', background='#F8F9FA')
                alarm_tree.item(item_id, tags=('even',))
            else:
                alarm_tree.tag_configure('odd', background='#FFFFFF')
                alarm_tree.item(item_id, tags=('odd',))

def save_alarms():
    try:
        with open(alarm_file, 'w', encoding='utf-8') as f:
            json.dump({
                'alarms': alarms,
                'time_format_24h': time_format_24h,
                'enable_hourly_chime': enable_hourly_chime
            }, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving alarms: {e}")

def load_alarms():
    global alarms, time_format_24h, enable_hourly_chime, last_hour
    
    if os.path.exists(alarm_file):
        try:
            with open(alarm_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                alarms = data.get('alarms', [])
                time_format_24h = data.get('time_format_24h', True)
                enable_hourly_chime = data.get('enable_hourly_chime', False)
                
                for alarm in alarms:
                    alarm['snooze_time'] = None
                
                alarms.sort(key=lambda x: x['time'])
                
        except Exception as e:
            print(f"Error loading alarms: {e}")
            alarms = []
    
    last_hour = get_current_hour()

def toggle_hourly_chime():
    global enable_hourly_chime
    enable_hourly_chime = not enable_hourly_chime
    
    if enable_hourly_chime:
        chime_btn.config(text="🔕 关闭整点报时", bg="#FF6B6B", fg="white")
    else:
        chime_btn.config(text="🔔 开启整点报时", bg="#4ECDC4", fg="white")
    
    save_alarms()

def create_alarm_tree(parent):
    global alarm_tree
    
    columns = ("status", "time", "message", "extra")
    
    alarm_tree = ttk.Treeview(parent, columns=columns, show="headings", 
                                 height=10, selectmode=BROWSE)
    
    alarm_tree.heading("status", text="状态")
    alarm_tree.heading("time", text="闹钟时间")
    alarm_tree.heading("message", text="播报消息")
    alarm_tree.heading("extra", text="附加信息")
    
    alarm_tree.column("status", width=50, anchor=CENTER, minwidth=50)
    alarm_tree.column("time", width=100, anchor=CENTER, minwidth=80)
    alarm_tree.column("message", width=200, anchor=W, minwidth=100)
    alarm_tree.column("extra", width=120, anchor=CENTER, minwidth=80)
    
    style = ttk.Style()
    style.configure("Treeview", 
                    background="#FFFFFF",
                    foreground="#333333",
                    rowheight=28,
                    fieldbackground="#FFFFFF",
                    font=("Arial", 10))
    
    style.configure("Treeview.Heading",
                    background="#4A90D9",
                    foreground="white",
                    font=("Arial", 10, "bold"))
    
    style.map('Treeview', selectedbackground='#4A90D9', selectedforeground='white')
    
    alarm_tree.bind('<Double-1>', show_inline_edit)
    alarm_tree.bind('<Button-3>', on_right_click)
    alarm_tree.bind('<Return>', show_inline_edit)
    
    scrollbar = Scrollbar(parent, orient=VERTICAL, command=alarm_tree.yview)
    alarm_tree.config(yscrollcommand=scrollbar.set)
    
    alarm_tree.pack(side=LEFT, fill=BOTH, expand=True)
    scrollbar.pack(side=RIGHT, fill=Y)

root = Tk()
root.title("高级时钟闹钟")
root.geometry("600x620")
root.minsize(550, 550)
root.resizable(True, True)

load_alarms()

root.columnconfigure(0, weight=1)
root.rowconfigure(3, weight=1)

clock_frame = Frame(root)
clock_frame.pack(pady=10, fill=X)

format_frame = Frame(root)
format_frame.pack(pady=5, fill=X)

alarm_input_frame = Frame(root, bg="#F0F0F0", relief=GROOVE, bd=2)
alarm_input_frame.pack(pady=10, padx=15, fill=X)

list_frame = Frame(root)
list_frame.pack(pady=10, padx=15, fill=BOTH, expand=True)
list_frame.columnconfigure(0, weight=1)
list_frame.rowconfigure(1, weight=1)

settings_frame = Frame(root)
settings_frame.pack(pady=10, fill=X)

time_label = Label(clock_frame, font=("Arial", 48, "bold"), fg="#2C3E50")
date_label = Label(clock_frame, font=("Arial", 18), fg="#7F8C8D")

format_label = Label(format_frame, text=f"当前格式: {'24小时制' if time_format_24h else '12小时制'}", 
                     font=("Arial", 10))
format_btn = Button(format_frame, text="切换到12小时制" if time_format_24h else "切换到24小时制", 
                    command=toggle_time_format, font=("Arial", 10), bg="#3498DB", fg="white", padx=10)

input_title = Label(alarm_input_frame, text="添加新闹钟", font=("Arial", 12, "bold"), 
                    bg="#F0F0F0", fg="#2C3E50")
input_title.grid(row=0, column=0, columnspan=6, padx=15, pady=(10, 5), sticky=W)

alarm_label = Label(alarm_input_frame, text=f"时间:", 
                     font=("Arial", 10), bg="#F0F0F0")
alarm_entry = Entry(alarm_input_frame, width=18, font=("Arial", 11))

alarm_message_label = Label(alarm_input_frame, text="消息:", 
                              font=("Arial", 10), bg="#F0F0F0")
alarm_message_entry = Entry(alarm_input_frame, width=25, font=("Arial", 11))

set_alarm_button = Button(alarm_input_frame, text="➕ 添加闹钟", command=set_alarm, 
                           font=("Arial", 10, "bold"), bg="#27AE60", fg="white", padx=15, pady=5)

edit_button = Button(alarm_input_frame, text="✏️ 编辑", command=show_inline_edit, 
                      font=("Arial", 10), bg="#F39C12", fg="white", padx=10, pady=5)

delete_button = Button(alarm_input_frame, text="🗑️ 删除", command=delete_alarm, 
                        font=("Arial", 10), bg="#E74C3C", fg="white", padx=10, pady=5)

list_title = Label(list_frame, text="闹钟列表 (双击编辑 / 右键切换状态)", 
                   font=("Arial", 10, "bold"), fg="#34495E")
list_title.pack(anchor=W, pady=(0, 5))

create_alarm_tree(list_frame)

if enable_hourly_chime:
    chime_btn = Button(settings_frame, text="🔕 关闭整点报时", 
                       command=toggle_hourly_chime, font=("Arial", 10, "bold"), 
                       bg="#FF6B6B", fg="white", padx=15, pady=5)
else:
    chime_btn = Button(settings_frame, text="🔔 开启整点报时", 
                       command=toggle_hourly_chime, font=("Arial", 10, "bold"), 
                       bg="#4ECDC4", fg="white", padx=15, pady=5)

time_label.pack()
date_label.pack()

format_label.pack(side=LEFT, padx=10)
format_btn.pack(side=LEFT, padx=10)

alarm_input_frame.columnconfigure(0, weight=0)
alarm_input_frame.columnconfigure(1, weight=0)
alarm_input_frame.columnconfigure(2, weight=0)
alarm_input_frame.columnconfigure(3, weight=0)
alarm_input_frame.columnconfigure(4, weight=0)
alarm_input_frame.columnconfigure(5, weight=1)

alarm_label.grid(row=1, column=0, padx=(15, 5), pady=5, sticky=E)
alarm_entry.grid(row=1, column=1, padx=5, pady=5, sticky=W)
alarm_message_label.grid(row=1, column=2, padx=(10, 5), pady=5, sticky=E)
alarm_message_entry.grid(row=1, column=3, padx=5, pady=5, sticky=W)
set_alarm_button.grid(row=1, column=4, padx=(15, 5), pady=5)
edit_button.grid(row=1, column=5, padx=5, pady=5, sticky=W)
delete_button.grid(row=2, column=0, columnspan=6, padx=15, pady=10)

chime_btn.pack(pady=5)

update_alarm_list()

update_clock()
check_alarms()

root.mainloop()
