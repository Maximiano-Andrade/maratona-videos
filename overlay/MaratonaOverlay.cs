// MaratonaOverlay.cs — Ícones sobrepostos (⏳ / ✅) nos vídeos, dentro do Explorer.
//
// O Explorer pergunta a cada handler "este arquivo é seu?" (IsMemberOf) para
// cada item que exibe. Para ser instantâneo, esta DLL não abre os vídeos:
// consulta um índice em memória carregado de %APPDATA%\MaratonaVideos\overlay\*.txt,
// que o app Python mantém atualizado. Linhas: "W<TAB>caminho" (⏳) e "D<TAB>caminho" (✅).
//
// Compilado com o csc.exe do .NET Framework 4 (já vem no Windows) por tools\build_overlay.py.

using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

[assembly: AssemblyTitle("Maratona - icones sobrepostos")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: ComVisible(false)]

namespace MaratonaOverlay
{
    [ComImport]
    [Guid("0C6C4200-C589-11D0-999A-00C04FD655E1")]
    [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IShellIconOverlayIdentifier
    {
        [PreserveSig] int IsMemberOf([MarshalAs(UnmanagedType.LPWStr)] string path, uint attributes);
        [PreserveSig] int GetOverlayInfo(IntPtr iconFileBuffer, int iconFileBufferSize, out int iconIndex, out uint flags);
        [PreserveSig] int GetPriority(out int priority);
    }

    /// <summary>Índice caminho -> status, recarregado quando os arquivos .txt mudam.</summary>
    internal static class StatusIndex
    {
        private static readonly object Gate = new object();
        private static readonly string Dir = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "MaratonaVideos", "overlay");

        private static Dictionary<string, char> map = new Dictionary<string, char>(StringComparer.OrdinalIgnoreCase);
        private static DateTime lastCheck = DateTime.MinValue;
        private static long signature = -1;

        public static char Lookup(string path)
        {
            lock (Gate)
            {
                DateTime now = DateTime.UtcNow;
                if ((now - lastCheck).TotalMilliseconds > 700)
                {
                    lastCheck = now;
                    RefreshIfChanged();
                }
                char code;
                return map.TryGetValue(path, out code) ? code : '\0';
            }
        }

        private static void RefreshIfChanged()
        {
            try
            {
                if (!Directory.Exists(Dir))
                {
                    if (map.Count > 0) map = new Dictionary<string, char>(StringComparer.OrdinalIgnoreCase);
                    signature = -1;
                    return;
                }
                string[] files = Directory.GetFiles(Dir, "*.txt");
                long sig = files.Length;
                foreach (string f in files)
                    sig = sig * 31 + File.GetLastWriteTimeUtc(f).Ticks + new FileInfo(f).Length;
                if (sig == signature) return;

                var fresh = new Dictionary<string, char>(StringComparer.OrdinalIgnoreCase);
                foreach (string f in files)
                {
                    try
                    {
                        foreach (string line in File.ReadAllLines(f, Encoding.UTF8))
                            if (line.Length > 2 && line[1] == '\t')
                                fresh[line.Substring(2)] = line[0];
                    }
                    catch (IOException) { /* arquivo sendo regravado: lê na próxima */ return; }
                }
                map = fresh;
                signature = sig;
            }
            catch (Exception) { /* nunca derrubar o Explorer */ }
        }
    }

    public abstract class OverlayBase : IShellIconOverlayIdentifier
    {
        protected abstract char Code { get; }
        protected abstract string IconFile { get; }
        protected abstract int Priority { get; }

        public int IsMemberOf(string path, uint attributes)
        {
            try { return StatusIndex.Lookup(path) == Code ? 0 /*S_OK*/ : 1 /*S_FALSE*/; }
            catch (Exception) { return 1; }
        }

        public int GetOverlayInfo(IntPtr iconFileBuffer, int iconFileBufferSize, out int iconIndex, out uint flags)
        {
            iconIndex = 0;
            flags = 0x1; // ISIOI_ICONFILE
            string dir = Path.GetDirectoryName(typeof(OverlayBase).Assembly.Location);
            char[] chars = (Path.Combine(dir, IconFile) + "\0").ToCharArray();
            if (chars.Length > iconFileBufferSize) return unchecked((int)0x80004005); // E_FAIL
            Marshal.Copy(chars, 0, iconFileBuffer, chars.Length);
            return 0;
        }

        public int GetPriority(out int priority)
        {
            priority = Priority;
            return 0;
        }
    }

    [ComVisible(true)]
    [Guid("6A3C1E52-8F4B-4D7E-9C21-5B0D7A1E9F01")]
    [ClassInterface(ClassInterfaceType.None)]
    public class DoneOverlay : OverlayBase
    {
        protected override char Code { get { return 'D'; } }
        protected override string IconFile { get { return "concluido.ico"; } }
        protected override int Priority { get { return 0; } }
    }

    [ComVisible(true)]
    [Guid("6A3C1E52-8F4B-4D7E-9C21-5B0D7A1E9F02")]
    [ClassInterface(ClassInterfaceType.None)]
    public class WatchingOverlay : OverlayBase
    {
        protected override char Code { get { return 'W'; } }
        protected override string IconFile { get { return "andamento.ico"; } }
        protected override int Priority { get { return 1; } }
    }
}
