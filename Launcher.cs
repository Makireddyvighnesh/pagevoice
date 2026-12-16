using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

class Launcher : NativeWindow {
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h, int id, uint mods, uint key);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    readonly NotifyIcon tray = new NotifyIcon();
    readonly Timer retry = new Timer { Interval = 5000 };
    bool selection, page;

    void Register() {
        selection = selection || RegisterHotKey(Handle, 1, 0x4003, 'R');
        page = page || RegisterHotKey(Handle, 2, 0x4003, 'G');
        retry.Enabled = !(selection && page);
        tray.Text = "Pagevoice | Ctrl+Alt+R " + (selection ? "ready" : "busy")
                  + " | Ctrl+Alt+G " + (page ? "ready" : "busy");
    }

    void Explain() {
        tray.ShowBalloonTip(6000, "Pagevoice",
            "Ctrl+Alt+R reads selected text. Ctrl+Alt+G reads the page.\n" +
            "Ctrl+Alt+P pauses or resumes. Ctrl+Alt+K stops." +
            (retry.Enabled ? "\nA shortcut is busy. Retrying every five seconds." : ""),
            ToolTipIcon.Info);
    }

    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x312) {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            string mode = m.WParam.ToInt32() == 1 ? "--selection" : "--page";
            var start = new ProcessStartInfo(Path.Combine(dir, @".venv\Scripts\pythonw.exe"),
                "reader.py " + mode + " " + GetForegroundWindow().ToInt64());
            start.WorkingDirectory = dir;
            start.UseShellExecute = false;
            try {
                if (!File.Exists(Path.Combine(dir, "reader.py")))
                    throw new FileNotFoundException("Missing reader.py. Run install.ps1 again.");
                Process.Start(start);
            } catch (Exception e) {
                MessageBox.Show(e.Message, "Pagevoice could not start the reader");
            }
        }
        base.WndProc(ref m);
    }

    [STAThread] static void Main() {
        bool first;
        using (var mutex = new System.Threading.Mutex(true, "Pagevoice.Hotkeys.Local", out first)) {
            if (!first) return;
            var app = new Launcher();
            app.CreateHandle(new CreateParams());
            app.tray.Icon = SystemIcons.Information;
            var menu = new ContextMenuStrip();
            menu.Items.Add("Pagevoice shortcuts", null, delegate { app.Explain(); });
            menu.Items.Add("Exit Pagevoice", null, delegate { Application.ExitThread(); });
            app.tray.ContextMenuStrip = menu;
            app.tray.DoubleClick += delegate { app.Explain(); };
            app.retry.Tick += delegate { app.Register(); };
            app.Register();
            app.tray.Visible = true;
            if (app.retry.Enabled) app.Explain();
            try { Application.Run(); }
            finally {
                app.tray.Dispose();
                app.retry.Dispose();
                app.DestroyHandle();
            }
        }
    }
}
