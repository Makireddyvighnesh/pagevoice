using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

class Launcher : NativeWindow {
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h, int id, uint mods, uint key);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();

    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x312) {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            string mode = m.WParam.ToInt32() == 1 ? "--selection" : "--page";
            var start = new ProcessStartInfo(Path.Combine(dir, @".venv\Scripts\pythonw.exe"),
                "reader.py " + mode + " " + GetForegroundWindow().ToInt64());
            start.WorkingDirectory = dir;
            start.UseShellExecute = false;
            Process.Start(start);
        }
        base.WndProc(ref m);
    }

    [STAThread] static void Main() {
        bool first;
        using (var mutex = new System.Threading.Mutex(true, "Pagevoice.Hotkeys.Local", out first)) {
            if (!first) return;
            var app = new Launcher();
            app.CreateHandle(new CreateParams());
            if (!RegisterHotKey(app.Handle, 1, 0x4003, 'R') || !RegisterHotKey(app.Handle, 2, 0x4003, 'G')) {
                MessageBox.Show("Ctrl+Alt+R or Ctrl+Alt+G is in use.", "Pagevoice");
                return;
            }
            Application.Run();
            GC.KeepAlive(app);
        }
    }
}
