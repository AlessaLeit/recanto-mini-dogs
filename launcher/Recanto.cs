// Recanto Mini Dogs.exe - abre o sistema com uma janela simples (letras grandes).
// Executa "Abrir Sistema.bat" (na mesma pasta) sem mostrar a tela preta de comandos.
// Compila com o csc.exe que já vem no Windows: veja "Gerar Executavel.bat".
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading;
using System.Windows.Forms;

static class Program
{
    [STAThread]
    static void Main()
    {
        bool primeira;
        // Impede abrir duas vezes ao mesmo tempo (duplo clique repetido)
        using (Mutex trava = new Mutex(true, "RecantoMiniDogsLauncher", out primeira))
        {
            if (!primeira) return;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Janela());
        }
    }
}

class Janela : Form
{
    static readonly Color Marrom = Color.FromArgb(59, 42, 26);
    static readonly Color Dourado = Color.FromArgb(212, 168, 67);
    static readonly Color Creme = Color.FromArgb(250, 246, 239);

    Label titulo, status, detalhe;
    ProgressBar barra;
    Button btnTentar, btnFechar;
    System.Windows.Forms.Timer fechamento;
    Process processo;
    StringBuilder erros = new StringBuilder();
    bool emErro;
    string pasta;

    public Janela()
    {
        Text = "Recanto Mini Dogs";
        ClientSize = new Size(640, 340);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = true;
        ControlBox = false; // só libera o X no final, para não interromper no meio
        BackColor = Creme;
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

        titulo = new Label();
        titulo.Text = "Recanto Mini Dogs";
        titulo.Font = new Font("Segoe UI", 24, FontStyle.Bold);
        titulo.ForeColor = Marrom;
        titulo.SetBounds(24, 20, 592, 52);
        Controls.Add(titulo);

        status = new Label();
        status.Font = new Font("Segoe UI", 17, FontStyle.Bold);
        status.ForeColor = Marrom;
        status.SetBounds(24, 88, 592, 70);
        Controls.Add(status);

        detalhe = new Label();
        detalhe.Font = new Font("Segoe UI", 13);
        detalhe.ForeColor = Color.FromArgb(122, 98, 81);
        detalhe.SetBounds(24, 160, 592, 100);
        Controls.Add(detalhe);

        barra = new ProgressBar();
        barra.Style = ProgressBarStyle.Marquee;
        barra.MarqueeAnimationSpeed = 30;
        barra.SetBounds(24, 276, 592, 22);
        Controls.Add(barra);

        btnTentar = Botao("Tentar de novo", 24, 270, 280);
        btnTentar.Click += delegate { Iniciar(); };
        btnFechar = Botao("Fechar", 336, 270, 280);
        btnFechar.Click += delegate { Close(); };
        Controls.Add(btnTentar);
        Controls.Add(btnFechar);

        pasta = AppDomain.CurrentDomain.BaseDirectory;
        Shown += delegate { Iniciar(); };
    }

    Button Botao(string texto, int x, int y, int largura)
    {
        Button b = new Button();
        b.Text = texto;
        b.Font = new Font("Segoe UI", 15, FontStyle.Bold);
        b.BackColor = Marrom;
        b.ForeColor = Dourado;
        b.FlatStyle = FlatStyle.Flat;
        b.SetBounds(x, y, largura, 52);
        b.Visible = false;
        return b;
    }

    void Mostrar(string principal, string complemento)
    {
        status.Text = principal;
        detalhe.Text = complemento;
    }

    void Iniciar()
    {
        string bat = Path.Combine(pasta, "Abrir Sistema.bat");
        if (!File.Exists(bat) || !File.Exists(Path.Combine(pasta, "docker-compose.local.yml")))
        {
            Falhar("Não encontrei os arquivos do sistema.",
                "Este programa precisa ficar dentro da pasta do sistema (junto do arquivo \"Abrir Sistema.bat\").");
            return;
        }

        emErro = false;
        erros.Length = 0;
        btnTentar.Visible = false;
        btnFechar.Visible = false;
        barra.Visible = true;
        ControlBox = false;
        Mostrar("Abrindo o sistema...", "Aguarde, isso pode levar alguns minutos na primeira vez do dia.");

        ProcessStartInfo psi = new ProcessStartInfo("cmd.exe", "/c \"\"" + bat + "\"\"");
        psi.WorkingDirectory = pasta;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.RedirectStandardInput = true;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        psi.StandardOutputEncoding = Encoding.UTF8;
        psi.EnvironmentVariables["RECANTO_SEM_PAUSA"] = "1";

        try
        {
            processo = new Process();
            processo.StartInfo = psi;
            processo.EnableRaisingEvents = true;
            processo.SynchronizingObject = this;
            processo.OutputDataReceived += delegate (object s, DataReceivedEventArgs e) { Linha(e.Data); };
            processo.ErrorDataReceived += delegate (object s, DataReceivedEventArgs e) { Linha(e.Data); };
            processo.Exited += delegate { Terminou(); };
            processo.Start();
            processo.StandardInput.Close();
            processo.BeginOutputReadLine();
            processo.BeginErrorReadLine();
        }
        catch (Exception ex)
        {
            Falhar("Não consegui iniciar.", ex.Message);
        }
    }

    void Linha(string linha)
    {
        if (linha == null) return;
        linha = linha.Trim();
        if (linha.Length == 0) return;

        if (linha.Contains("[!]")) emErro = true;
        if (emErro)
        {
            erros.AppendLine(linha.Replace("[!]", "").Trim());
            return;
        }

        if (linha.Contains("[1/4]"))
            Mostrar("Preparando o computador...", "Ligando o programa de apoio (Docker). Pode levar até 2 minutos.");
        else if (linha.Contains("[2/4]"))
            Mostrar("Iniciando o sistema...", "Na primeira vez pode demorar alguns minutos. Não feche esta janela.");
        else if (linha.Contains("[3/4]"))
            Mostrar("Quase pronto...", "Esperando o sistema responder.");
        else if (linha.Contains("[4/4]"))
            Mostrar("Guardando uma cópia de segurança...", "Isso protege as informações do dia.");
        else if (linha.Contains("Tudo pronto"))
            Mostrar("Pronto!", "O sistema vai abrir no navegador agora.");
    }

    void Terminou()
    {
        processo.WaitForExit();
        if (processo.ExitCode == 0 && !emErro)
        {
            barra.Style = ProgressBarStyle.Continuous;
            barra.Value = barra.Maximum;
            Mostrar("Pronto!", "O sistema abriu no navegador. Esta janela vai fechar sozinha.");
            ControlBox = true;
            fechamento = new System.Windows.Forms.Timer();
            fechamento.Interval = 3000;
            fechamento.Tick += delegate { fechamento.Stop(); Close(); };
            fechamento.Start();
        }
        else
        {
            string motivo = erros.ToString().Trim();
            if (motivo.Length == 0) motivo = "Ocorreu um problema ao abrir o sistema.";
            Falhar("Não foi possível abrir o sistema.", motivo + "\r\n\r\nSe continuar assim, chame quem cuida do sistema.");
        }
    }

    void Falhar(string principal, string complemento)
    {
        barra.Visible = false;
        ControlBox = true;
        Mostrar(principal, complemento);
        btnTentar.Visible = true;
        btnFechar.Visible = true;
    }
}
