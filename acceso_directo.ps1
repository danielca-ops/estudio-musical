# Crea el acceso directo en el escritorio y en el menu Inicio.
# El identificador hace que Windows use el icono de la app en la barra de tareas.
$codigo = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
[ComImport, Guid("00021401-0000-0000-C000-000000000046")] class CShellLink {}
[StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PropKey { public Guid fmtid; public uint pid; }
[StructLayout(LayoutKind.Sequential)] public struct PropVar { public ushort vt, r1, r2, r3; public IntPtr p, x; }
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPropertyStore {
  void GetCount(out uint n); void GetAt(uint i, out PropKey k); void GetValue(ref PropKey k, out PropVar v);
  void SetValue(ref PropKey k, ref PropVar v); void Commit();
}
public static class Acceso {
  public static void PonerId(string ruta, string id) {
    object o = new CShellLink();
    ((IPersistFile)o).Load(ruta, 2);
    IPropertyStore s = (IPropertyStore)o;
    PropKey k = new PropKey(); k.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"); k.pid = 5;
    PropVar v = new PropVar(); v.vt = 31; v.p = Marshal.StringToCoTaskMemUni(id);
    s.SetValue(ref k, ref v); s.Commit();
    ((IPersistFile)o).Save(ruta, true);
    Marshal.FreeCoTaskMem(v.p);
  }
}
'@
try { Add-Type -TypeDefinition $codigo } catch { }
$ws = New-Object -ComObject WScript.Shell
foreach ($d in 'Desktop', 'Programs') {
  try {
    $ruta = Join-Path ([Environment]::GetFolderPath($d)) 'Estudio Musical.lnk'
    $l = $ws.CreateShortcut($ruta)
    $l.TargetPath = Join-Path $PSScriptRoot 'entorno\Scripts\pythonw.exe'
    $l.Arguments = '"' + (Join-Path $PSScriptRoot 'app.py') + '"'
    $l.WorkingDirectory = $PSScriptRoot
    $l.IconLocation = (Join-Path $PSScriptRoot 'icono.ico') + ',0'
    $l.Save()
  } catch {
    Write-Host '  Shortcut not created, use iniciar.bat. / Sin acceso directo: usa iniciar.bat.'
    continue
  }
  try { [Acceso]::PonerId($ruta, 'EstudioMusical.App') } catch { }
}
