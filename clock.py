from tkinter import *
from tkinter import messagebox
from tkinter import ttk
import datetime
import platform
import threading
import json
import os

# Check the operating system for sound notifications
if platform.system() == "Windows":
    import winsound
else:
    import os

# Global variables
time_format_24h = True  # True for 24h, False for 12h
alarms = []  # List of alarm dictionaries: {'time': 'HH:MM', 'enabled': True, 'snooze_time': None, 'message': ''}
alarm_file = "alarms.json"
last_hour = -1
snooze_minutes = 5  # Default snooze time in minutes

# Voice settings
enable_hourly_chime = False
alarm_speech_message = "现在是{time}，时间到了！"

def get_time():
    """
    Fetches the current time and date.
    
    Returns:
        tuple: A tuple containing the current time (string) and date (string).
    """
    now = datetime.datetime.now()
    global time_format_24h
    
    if time_format_24h:
        current_time = now.strftime("%H:%M:%S")
    else:
        current_time = now.strftime("%I:%M:%S %p")
    
    current_date = now.strftime("%Y-%m-%d")
    return current_time, current_date

def get_time_24h():
    """
    Gets current time in 24-hour format for internal comparison.
    """
    now = datetime.datetime.now()
    return now.strftime("%H:%M")

def get_current_hour():
    """
    Gets current hour for hourly chime.
    """
    now = datetime.datetime.now()
    return now.hour

def update_clock():
    """
    Updates the displayed time and date on the GUI.
    """
    current_time, current_date = get_time()
    time_label.config(text=current_time)
    date_label.config(text=current_date)
    root.after(1000, update_clock)  # Schedule next update after 1 second

def toggle_time_format():
    """
    Toggles between 24-hour and 12-hour time format.
    """
    global time_format_24h
    time_format_24h = not time_format_24h
    
    if time_format_24h:
        format_btn.config(text="切换到12小时制")
        format_label.config(text="当前格式: 24小时制")
        alarm_label.config(text="设置闹钟 (HH:MM):")
    else:
        format_btn.config(text="切换到24小时制")
        format_label.config(text="当前格式: 12小时制")
        alarm_label.config(text="设置闹钟 (HH:MM 或 HH:MM AM/PM):")
    
    update_alarm_list()

def check_alarms():
    """
    Periodically checks if any alarm should ring.
    """
    global last_hour, enable_hourly_chime
    
    current_time_24h = get_time_24h()
    current_hour = get_current_hour()
    
    # Check for hourly chime
    if enable_hourly_chime and current_hour != last_hour:
        now = datetime.datetime.now()
        if now.minute == 0:
            last_hour = current_hour
            speak_hourly_chime(current_hour)
    
    # Check alarms
    for alarm in alarms:
        if not alarm.get('enabled', True):
            continue
        
        alarm_time = alarm['time']
        snooze_time = alarm.get('snooze_time')
        
        # Check if snooze time has arrived
        if snooze_time:
            if current_time_24h == snooze_time:
                trigger_alarm(alarm, is_snooze=True)
                alarm['snooze_time'] = None
                save_alarms()
        else:
            # Check regular alarm time
            if current_time_24h == alarm_time:
                trigger_alarm(alarm, is_snooze=False)
    
    root.after(1000, check_alarms)

def trigger_alarm(alarm, is_snooze=False):
    """
    Triggers the alarm notification.
    """
    alarm_time = alarm['time']
    message = alarm.get('message', '')
    
    # Show message
    if is_snooze:
        title = "贪睡提醒"
        msg = f"贪睡时间到！原闹钟时间: {alarm_time}"
    else:
        title = "闹钟"
        msg = f"闹钟响铃: {alarm_time}"
    
    if message:
        msg += f"\n{message}"
    
    # Play sound in a separate thread
    sound_thread = threading.Thread(target=play_sound)
    sound_thread.start()
    
    # Show notification
    show_alarm_window(alarm, title, msg)

def show_alarm_window(alarm, title, message):
    """
    Shows a custom alarm window with snooze and dismiss options.
    """
    alarm_window = Toplevel(root)
    alarm_window.title(title)
    alarm_window.geometry("350x200")
    alarm_window.resizable(False, False)
    alarm_window.attributes('-topmost', True)
    
    # Center the window
    alarm_window.update_idletasks()
    width = alarm_window.winfo_width()
    height = alarm_window.winfo_height()
    x = (alarm_window.winfo_screenwidth() // 2) - (width // 2)
    y = (alarm_window.winfo_screenheight() // 2) - (height // 2)
    alarm_window.geometry('{}x{}+{}+{}'.format(width, height, x, y))
    
    # Message label
    Label(alarm_window, text=message, font=("Arial", 12), wraplength=300).pack(pady=20)
    
    # Snooze time options
    snooze_frame = Frame(alarm_window)
    snooze_frame.pack(pady=10)
    
    Label(snooze_frame, text="贪睡时间:").pack(side=LEFT, padx=5)
    
    snooze_var = StringVar(value="5")
    snooze_options = ["1", "5", "10", "15", "30"]
    snooze_menu = ttk.Combobox(snooze_frame, textvariable=snooze_var, 
                                 values=snooze_options, width=5, state="readonly")
    snooze_menu.pack(side=LEFT, padx=5)
    Label(snooze_frame, text="分钟").pack(side=LEFT)
    
    # Buttons frame
    btn_frame = Frame(alarm_window)
    btn_frame.pack(pady=10)
    
    def snooze():
        minutes = int(snooze_var.get())
        set_snooze(alarm, minutes)
        alarm_window.destroy()
    
    def dismiss():
        # Remove alarm from list if not a snooze
        if alarm in alarms:
            alarms.remove(alarm)
            update_alarm_list()
            save_alarms()
        alarm_window.destroy()
    
    snooze_btn = Button(btn_frame, text=f"贪睡 {snooze_var.get()} 分钟", 
                         command=snooze, font=("Arial", 10), width=12)
    snooze_btn.pack(side=LEFT, padx=10)
    
    dismiss_btn = Button(btn_frame, text="关闭", command=dismiss, 
                          font=("Arial", 10), width=12)
    dismiss_btn.pack(side=LEFT, padx=10)
    
    # Speak alarm message
    threading.Thread(target=speak_alarm_message, args=(alarm,)).start()

def set_snooze(alarm, minutes):
    """
    Sets snooze time for an alarm.
    """
    now = datetime.datetime.now()
    snooze_time = now + datetime.timedelta(minutes=minutes)
    alarm['snooze_time'] = snooze_time.strftime("%H:%M")
    save_alarms()
    messagebox.showinfo("贪睡已设置", f"将在 {minutes} 分钟后再次提醒")

def play_sound():
    """
    Plays a notification sound.
    """
    if platform.system() == "Windows":
        # Play a beep sound multiple times
        for _ in range(3):
            winsound.Beep(800, 500)
            winsound.Beep(1000, 500)
    else:
        # For macOS and Linux
        os.system('say "Alarm ringing!"')

def speak_hourly_chime(hour):
    """
    Speaks the hourly chime.
    """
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
    """
    Speaks the alarm message.
    """
    alarm_time = alarm['time']
    custom_message = alarm.get('message', '')
    
    # Parse time for speech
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
    """
    Speaks text using system speech engine.
    """
    if platform.system() == "Windows":
        try:
            import comtypes.client
            voice = comtypes.client.CreateObject("SAPI.SpVoice")
            voice.Speak(text)
        except ImportError:
            # Fallback to simple beep if SAPI not available
            winsound.Beep(1000, 1000)
    elif platform.system() == "Darwin":  # macOS
        os.system(f'say "{text}"')
    else:  # Linux
        # Try espeak
        os.system(f'espeak "{text}" 2>/dev/null || spd-say "{text}" 2>/dev/null')

def parse_time_input(time_str):
    """
    Parses time input, supporting both 24h and 12h formats.
    Returns time in 24h format (HH:MM) or raises ValueError.
    """
    time_str = time_str.strip().upper()
    
    # Try 24h format first
    try:
        parsed = datetime.datetime.strptime(time_str, "%H:%M")
        return parsed.strftime("%H:%M")
    except ValueError:
        pass
    
    # Try 12h format without AM/PM indicator
    try:
        parsed = datetime.datetime.strptime(time_str, "%I:%M")
        return parsed.strftime("%H:%M")
    except ValueError:
        pass
    
    # Try 12h format with AM/PM
    formats = ["%I:%M %p", "%I:%M%p", "%H:%M"]
    for fmt in formats:
        try:
            parsed = datetime.datetime.strptime(time_str, fmt)
            return parsed.strftime("%H:%M")
        except ValueError:
            continue
    
    raise ValueError(f"Invalid time format: {time_str}")

def format_time_for_display(time_24h):
    """
    Formats 24h time string for display based on current setting.
    """
    global time_format_24h
    
    parsed = datetime.datetime.strptime(time_24h, "%H:%M")
    
    if time_format_24h:
        return parsed.strftime("%H:%M")
    else:
        return parsed.strftime("%I:%M %p")

def set_alarm():
    """
    Sets an alarm based on user input.
    """
    alarm_time_str = alarm_entry.get().strip()
    alarm_message = alarm_message_entry.get().strip()
    
    if not alarm_time_str:
        messagebox.showerror("错误", "请输入闹钟时间")
        return
    
    try:
        alarm_time_24h = parse_time_input(alarm_time_str)
        
        # Check for duplicate alarms (same time)
        existing_times = [a['time'] for a in alarms]
        if alarm_time_24h in existing_times:
            messagebox.showwarning("重复闹钟", "该时间的闹钟已存在")
            return
        
        # Add new alarm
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
        
        # Clear input fields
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
    """
    Deletes a selected alarm from the list.
    """
    selection = alarm_listbox.curselection()
    if not selection:
        messagebox.showwarning("未选择", "请先选择要删除的闹钟")
        return
    
    index = selection[0]
    if 0 <= index < len(alarms):
        deleted_alarm = alarms.pop(index)
        update_alarm_list()
        save_alarms()
        display_time = format_time_for_display(deleted_alarm['time'])
        messagebox.showinfo("已删除", f"闹钟已删除: {display_time}")

def edit_alarm():
    """
    Edits a selected alarm.
    """
    selection = alarm_listbox.curselection()
    if not selection:
        messagebox.showwarning("未选择", "请先选择要编辑的闹钟")
        return
    
    index = selection[0]
    if 0 <= index < len(alarms):
        alarm = alarms[index]
        show_edit_window(alarm, index)

def show_edit_window(alarm, index):
    """
    Shows the edit window for an alarm.
    """
    edit_window = Toplevel(root)
    edit_window.title("编辑闹钟")
    edit_window.geometry("350x200")
    edit_window.resizable(False, False)
    edit_window.transient(root)
    edit_window.grab_set()
    
    # Center the window
    edit_window.update_idletasks()
    width = edit_window.winfo_width()
    height = edit_window.winfo_height()
    x = (edit_window.winfo_screenwidth() // 2) - (width // 2)
    y = (edit_window.winfo_screenheight() // 2) - (height // 2)
    edit_window.geometry('{}x{}+{}+{}'.format(width, height, x, y))
    
    # Time entry
    time_frame = Frame(edit_window)
    time_frame.pack(pady=10)
    
    Label(time_frame, text="闹钟时间:").pack(side=LEFT, padx=5)
    time_entry = Entry(time_frame, width=15)
    time_entry.pack(side=LEFT, padx=5)
    time_entry.insert(0, format_time_for_display(alarm['time']))
    
    # Message entry
    msg_frame = Frame(edit_window)
    msg_frame.pack(pady=10)
    
    Label(msg_frame, text="播报消息:").pack(side=LEFT, padx=5)
    msg_entry = Entry(msg_frame, width=25)
    msg_entry.pack(side=LEFT, padx=5)
    msg_entry.insert(0, alarm.get('message', ''))
    
    # Enabled checkbox
    enabled_var = BooleanVar(value=alarm.get('enabled', True))
    enabled_check = Checkbutton(edit_window, text="启用闹钟", variable=enabled_var)
    enabled_check.pack(pady=5)
    
    # Buttons
    btn_frame = Frame(edit_window)
    btn_frame.pack(pady=10)
    
    def save_edit():
        new_time_str = time_entry.get().strip()
        new_message = msg_entry.get().strip()
        new_enabled = enabled_var.get()
        
        try:
            new_time_24h = parse_time_input(new_time_str)
            
            # Check if time changed and conflicts with other alarms
            if new_time_24h != alarm['time']:
                for i, a in enumerate(alarms):
                    if i != index and a['time'] == new_time_24h:
                        messagebox.showwarning("重复闹钟", "该时间的闹钟已存在")
                        return
            
            # Update alarm
            alarm['time'] = new_time_24h
            alarm['message'] = new_message
            alarm['enabled'] = new_enabled
            alarm['snooze_time'] = None  # Clear snooze when editing
            
            alarms.sort(key=lambda x: x['time'])
            update_alarm_list()
            save_alarms()
            
            edit_window.destroy()
            messagebox.showinfo("成功", "闹钟已更新")
            
        except ValueError:
            messagebox.showerror("时间格式错误", 
                               "请输入有效的时间格式:\n"
                               "24小时制: HH:MM (例如 14:30)\n"
                               "12小时制: HH:MM AM/PM (例如 2:30 PM)")
    
    save_btn = Button(btn_frame, text="保存", command=save_edit, width=10)
    save_btn.pack(side=LEFT, padx=10)
    
    cancel_btn = Button(btn_frame, text="取消", command=edit_window.destroy, width=10)
    cancel_btn.pack(side=LEFT, padx=10)

def toggle_alarm_enabled(event=None):
    """
    Toggles alarm enabled state when double-clicked.
    """
    selection = alarm_listbox.curselection()
    if not selection:
        return
    
    index = selection[0]
    if 0 <= index < len(alarms):
        alarm = alarms[index]
        alarm['enabled'] = not alarm.get('enabled', True)
        update_alarm_list()
        save_alarms()

def update_alarm_list():
    """
    Updates the displayed list of active alarms.
    """
    alarm_listbox.delete(0, END)
    
    for alarm in alarms:
        time_24h = alarm['time']
        display_time = format_time_for_display(time_24h)
        enabled = alarm.get('enabled', True)
        message = alarm.get('message', '')
        snooze = alarm.get('snooze_time')
        
        # Build display text
        status = "✓" if enabled else "✗"
        snooze_text = f" [贪睡至: {format_time_for_display(snooze)}]" if snooze else ""
        msg_text = f" - {message}" if message else ""
        
        display_text = f"{status} {display_time}{snooze_text}{msg_text}"
        
        if enabled:
            alarm_listbox.insert(END, display_text)
            alarm_listbox.itemconfig(END, {'fg': 'black'})
        else:
            alarm_listbox.insert(END, display_text)
            alarm_listbox.itemconfig(END, {'fg': 'gray'})

def save_alarms():
    """
    Saves alarms to JSON file.
    """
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
    """
    Loads alarms from JSON file.
    """
    global alarms, time_format_24h, enable_hourly_chime, last_hour
    
    if os.path.exists(alarm_file):
        try:
            with open(alarm_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                alarms = data.get('alarms', [])
                time_format_24h = data.get('time_format_24h', True)
                enable_hourly_chime = data.get('enable_hourly_chime', False)
                
                # Clear any snooze times on startup (they may have passed)
                for alarm in alarms:
                    alarm['snooze_time'] = None
                
                # Sort alarms by time
                alarms.sort(key=lambda x: x['time'])
                
        except Exception as e:
            print(f"Error loading alarms: {e}")
            alarms = []
    
    # Initialize last_hour for hourly chime
    last_hour = get_current_hour()

def toggle_hourly_chime():
    """
    Toggles hourly chime on/off.
    """
    global enable_hourly_chime
    enable_hourly_chime = not enable_hourly_chime
    
    if enable_hourly_chime:
        chime_btn.config(text="关闭整点报时")
    else:
        chime_btn.config(text="开启整点报时")
    
    save_alarms()

# Create the main window
root = Tk()
root.title("高级时钟闹钟")
root.geometry("450x550")
root.resizable(False, False)

# Load saved data first
load_alarms()

# Create frames for better layout management
clock_frame = Frame(root)
clock_frame.pack(pady=10)

format_frame = Frame(root)
format_frame.pack(pady=5)

alarm_frame = Frame(root)
alarm_frame.pack(pady=10)

list_frame = Frame(root)
list_frame.pack(pady=10)

settings_frame = Frame(root)
settings_frame.pack(pady=5)

# Create labels for time and date
time_label = Label(clock_frame, font=("Arial", 48), fg="blue")
date_label = Label(clock_frame, font=("Arial", 20))

# Create time format toggle
format_label = Label(format_frame, text=f"当前格式: {'24小时制' if time_format_24h else '12小时制'}")
format_btn = Button(format_frame, text="切换到12小时制" if time_format_24h else "切换到24小时制", 
                    command=toggle_time_format)

# Create alarm entry field and buttons
alarm_label = Label(alarm_frame, text=f"设置闹钟 ({'HH:MM' if time_format_24h else 'HH:MM 或 HH:MM AM/PM'}):")
alarm_entry = Entry(alarm_frame, width=20)

# Message entry for alarm
alarm_message_label = Label(alarm_frame, text="播报消息 (可选):")
alarm_message_entry = Entry(alarm_frame, width=30)

# Buttons
set_alarm_button = Button(alarm_frame, text="设置闹钟", command=set_alarm, width=15)
edit_alarm_button = Button(alarm_frame, text="编辑选中", command=edit_alarm, width=15)
delete_alarm_button = Button(alarm_frame, text="删除选中", command=delete_alarm, width=15)

# Create alarm list display
alarm_listbox = Listbox(list_frame, font=("Arial", 12), height=10, width=45, selectmode=SINGLE)
alarm_scrollbar = Scrollbar(list_frame, orient=VERTICAL, command=alarm_listbox.yview)
alarm_listbox.config(yscrollcommand=alarm_scrollbar.set)

# Bind double-click to toggle enabled
alarm_listbox.bind('<Double-1>', toggle_alarm_enabled)

# Create settings buttons
chime_btn = Button(settings_frame, text="关闭整点报时" if enable_hourly_chime else "开启整点报时", 
                   command=toggle_hourly_chime, width=15)

# Arrange widgets
# Clock frame
time_label.pack()
date_label.pack()

# Format frame
format_label.pack(side=LEFT, padx=10)
format_btn.pack(side=LEFT, padx=10)

# Alarm frame
alarm_label.grid(row=0, column=0, columnspan=2, padx=5, pady=5, sticky=W)
alarm_entry.grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky=W+E)
alarm_message_label.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky=W)
alarm_message_entry.grid(row=3, column=0, columnspan=2, padx=5, pady=5, sticky=W+E)
set_alarm_button.grid(row=4, column=0, padx=5, pady=5)
edit_alarm_button.grid(row=4, column=1, padx=5, pady=5)
delete_alarm_button.grid(row=5, column=0, columnspan=2, padx=5, pady=5)

# List frame
alarm_listbox.grid(row=0, column=0)
alarm_scrollbar.grid(row=0, column=1, sticky="ns")

# Settings frame
chime_btn.pack(pady=5)

# Instructions label
instructions = Label(root, text="提示: 双击闹钟可启用/禁用", font=("Arial", 9), fg="gray")
instructions.pack(pady=5)

# Update alarm list with loaded data
update_alarm_list()

# Start updating the clock and checking alarms
update_clock()
check_alarms()

# Start the GUI event loop
root.mainloop()
