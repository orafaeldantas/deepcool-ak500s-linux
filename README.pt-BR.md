# deepcool-ak500s-linux

[![CI](https://github.com/orafaeldantas/deepcool-ak500s-linux/actions/workflows/ci.yml/badge.svg)](https://github.com/orafaeldantas/deepcool-ak500s-linux/actions/workflows/ci.yml)
![Licença: GPL-3.0](https://img.shields.io/badge/licen%C3%A7a-GPL--3.0-blue)
![Python 3.6+](https://img.shields.io/badge/python-3.6%2B-blue)

[English](README.md) · **Português (Brasil)**

Driver para Linux do display do cooler **DeepCool AK500S DIGITAL**.
Mostra a temperatura e o uso da CPU na tela do cooler, com a barra de carga e o alarme de
temperatura alta, como o aplicativo da DeepCool faz no Windows. Inicia sozinho toda vez que o
PC liga.

<!-- Adicione uma foto do seu cooler funcionando: docs/images/display.jpg -->
<!-- ![AK500S DIGITAL mostrando a temperatura da CPU no Linux](docs/images/display.jpg) -->

- **Um arquivo, sem dependências.** Só a biblioteca padrão do Python 3, que toda distro desktop já traz.
  Sem `pip`, sem compilar, sem módulo de kernel.
- **Funciona em qualquer distro.** O instalador detecta systemd, OpenRC ou runit e configura a inicialização automática.
- **Robusto.** Espera o display aparecer no boot e reconecta depois de suspender ou se o cabo USB for desconectado.
- **Seguro.** Roda como serviço do sistema isolado; uma regra udev permite usar sem `sudo` também.

---

## Sumário

- [Hardware suportado](#hardware-suportado)
- [Distribuições suportadas](#distribuições-suportadas)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Iniciar automaticamente com o PC](#iniciar-automaticamente-com-o-pc)
- [Configuração](#configuração)
- [Uso pela linha de comando](#uso-pela-linha-de-comando)
- [Atualizar](#atualizar)
- [Desinstalar](#desinstalar)
- [Solução de problemas](#solução-de-problemas)
- [Como funciona](#como-funciona)
- [Instalação manual](#instalação-manual)
- [Desenvolvimento](#desenvolvimento)
- [Créditos e licença](#créditos-e-licença)

---

## Hardware suportado

| Modelo | ID USB | Situação |
|---|---|---|
| AK500S DIGITAL | `3633:0004` | ✅ Testado |
| AK500S DIGITAL SE | `3633:0004` | 🟡 Mesmo protocolo, ainda não testado |
| AK400 DIGITAL / SE | `3633:0001` | 🟡 Mesmo protocolo, ainda não testado |
| AK620 DIGITAL / SE | `3633:0002` | 🟡 Mesmo protocolo, ainda não testado |
| AK500 DIGITAL | `3633:0003` | 🟡 Mesmo protocolo, ainda não testado |

Se você tem um dos modelos 🟡, [abra uma issue](https://github.com/orafaeldantas/deepcool-ak500s-linux/issues) contando se funcionou.

As séries **PRO**, **G2 NYX**, LS, LQ, AG e CH usam outros protocolos e não são suportadas.
Para elas, veja o [deepcool-digital-linux](https://github.com/Nortank12/deepcool-digital-linux).

## Distribuições suportadas

O instalador só precisa de um shell POSIX, Python 3.6+ e um dos sistemas de init abaixo.

| Distribuição | Init | Observações |
|---|---|---|
| Fedora Workstation / KDE | systemd | ✅ Testado com o cooler |
| Fedora Atomic (Silverblue, Kinoite, Bazzite) | systemd | `/usr/local` e `/etc` são graváveis, o instalador funciona normalmente |
| Ubuntu, Debian, Linux Mint, Pop!_OS, Zorin | systemd | |
| Arch, Manjaro, EndeavourOS, CachyOS | systemd | No Arch mínimo, instale o Python antes: `sudo pacman -S python` |
| openSUSE Tumbleweed / Leap | systemd | |
| Gentoo | OpenRC ou systemd | |
| Alpine | OpenRC | `sudo apk add python3` |
| Artix | OpenRC ou runit | |
| Void | runit | `sudo xbps-install python3` |
| NixOS | systemd | Use o [módulo NixOS](#nixos) em vez do instalador |

Só o Fedora foi testado com o cooler de verdade. As outras linhas são cobertas pelo CI
(instalação simulada para cada sistema de init), então devem funcionar; relatos são bem-vindos.

## Requisitos

1. **O cabo USB do display ligado num header USB 2.0 interno** da placa-mãe.
   O display tem um cabo próprio, separado do cabo do fan (PWM) e do ARGB.
2. **Python 3.6 ou mais novo.** Confira com `python3 --version`.
3. **O driver do sensor de temperatura da CPU.** Ele já é carregado sozinho em quase todas as
   distros: `k10temp` na AMD, `coretemp` na Intel. Confira com `ls /sys/class/hwmon/*/name | xargs cat`.

## Instalação

```bash
git clone https://github.com/orafaeldantas/deepcool-ak500s-linux.git
cd deepcool-ak500s-linux
sudo sh install.sh
```

Sem `git`? Baixe o ZIP pelo botão verde **Code** no GitHub, extraia, abra um terminal na pasta e
rode `sudo sh install.sh`.

Pronto: o display acende em um ou dois segundos e volta a funcionar sozinho a cada boot.

### O que o instalador faz

1. Detecta o sistema de init (systemd, OpenRC ou runit).
2. Verifica se o Python 3.6+ está disponível.
3. Copia o driver e os arquivos da tabela abaixo.
4. Recarrega o udev para o display ganhar as novas permissões na hora.
5. Em sistemas com SELinux (Fedora, RHEL), restaura os rótulos dos arquivos para o serviço poder rodar.
6. Ativa o serviço no boot e já o inicia.
7. Roda `deepcool-ak500s --list` para confirmar que o display foi encontrado.

| Arquivo | Para quê |
|---|---|
| `/usr/local/bin/deepcool-ak500s` | O driver |
| `/etc/deepcool-ak500s.conf` | Suas configurações (nunca é sobrescrito ao reinstalar) |
| `/etc/udev/rules.d/99-deepcool-ak500s.rules` | Dá acesso ao display sem `sudo` e cria `/dev/deepcool-ak500s` |
| `/etc/systemd/system/deepcool-ak500s.service` | Serviço (systemd) |
| `/etc/init.d/deepcool-ak500s` | Serviço (OpenRC) |
| `/etc/sv/deepcool-ak500s/run` ou `/etc/runit/sv/deepcool-ak500s/run` | Serviço (runit: Void, Artix) |

### Opções do instalador

```text
sudo sh install.sh                  instala, ativa no boot e inicia agora
sudo sh install.sh --uninstall      remove tudo (mantém o arquivo de configuração)
sudo sh install.sh --init openrc    força um sistema de init: systemd | openrc | runit | none
sudo sh install.sh --no-start       instala e ativa no boot, mas não inicia agora
sudo PREFIX=/usr sh install.sh      instala o programa em /usr/bin em vez de /usr/local/bin
DESTDIR=/tmp/pkg sh install.sh      copia os arquivos para outra raiz (para empacotadores)
```

## Iniciar automaticamente com o PC

O instalador já ativa o serviço, então não precisa fazer mais nada. Os comandos abaixo servem
para conferir, ligar ou desligar manualmente.

**systemd** (Fedora, Ubuntu, Debian, Mint, Arch, openSUSE…)

```bash
systemctl is-enabled deepcool-ak500s           # "enabled" = inicia com o PC
systemctl status deepcool-ak500s               # está rodando agora?
sudo systemctl disable --now deepcool-ak500s   # desliga (e tira do boot)
sudo systemctl enable --now deepcool-ak500s    # liga de novo
journalctl -u deepcool-ak500s -b               # logs desde o boot
```

**OpenRC** (Gentoo, Alpine, Artix-OpenRC)

```bash
rc-update show default | grep deepcool         # aparece = inicia com o PC
sudo rc-service deepcool-ak500s status
sudo rc-update del deepcool-ak500s default     # tira do boot
sudo rc-update add deepcool-ak500s default     # volta para o boot
cat /var/log/deepcool-ak500s.log
```

**runit** (Void, Artix-runit)

```bash
sudo sv status deepcool-ak500s
sudo rm /var/service/deepcool-ak500s                  # Void: tira do boot
sudo ln -s /etc/sv/deepcool-ak500s /var/service/      # Void: volta para o boot
# No Artix os caminhos são /etc/runit/sv e /run/runit/service
```

Se o display ainda não estiver pronto quando o serviço iniciar, o driver espera por ele;
a ordem do boot não importa.

## Configuração

Edite `/etc/deepcool-ak500s.conf` e reinicie o serviço.

```bash
sudo nano /etc/deepcool-ak500s.conf
sudo systemctl restart deepcool-ak500s      # ou: rc-service … restart / sv restart …
```

```ini
mode = auto          # temp, usage ou auto (alterna a cada 5 s)
update_ms = 1000     # intervalo de atualização, mínimo 100
fahrenheit = false   # °F em vez de °C
alarm = true         # liga o alarme quando a CPU esquentar
alarm_temp = 90      # limite do alarme (°C, ou °F se fahrenheit = true)
se = auto            # auto | true | false — protocolo DIGITAL SE
# sensor = /sys/class/hwmon/hwmon2/temp1_input   # força uma fonte de temperatura
```

| Opção | Valores | Padrão | O que faz |
|---|---|---|---|
| `mode` | `temp`, `usage`, `auto` | `auto` | O que os números mostram. `auto` alterna a cada 5 segundos |
| `update_ms` | ≥ 100 | `1000` | Frequência de atualização, em milissegundos |
| `fahrenheit` | `true` / `false` | `false` | Unidade da temperatura |
| `alarm` | `true` / `false` | `true` | Liga o alarme do display acima de `alarm_temp` |
| `alarm_temp` | número | `90` (°C) / `194` (°F) | Limite do alarme |
| `se` | `auto`, `true`, `false` | `auto` | Detecta a versão DIGITAL SE pelo nome USB. Force só se a tela ficar apagada |
| `sensor` | caminho | automático | Um arquivo `*_input` em milésimos de grau, se a detecção escolher o sensor errado |

A barra de status sempre acompanha o uso da CPU, em qualquer modo.

## Uso pela linha de comando

O programa também roda à mão. Pare o serviço antes, para os dois não disputarem o display.

```text
deepcool-ak500s [opções]

  -c, --config ARQ    arquivo de configuração (padrão: /etc/deepcool-ak500s.conf)
  -m, --mode MODO     temp, usage ou auto
  -u, --update MS     intervalo de atualização em milissegundos
  -f, --fahrenheit    mostra em °F
  -a, --alarm         liga o alarme
  --alarm-temp N      limite do alarme
  --sensor ARQ        arquivo de temperatura a usar
  --se / --no-se      força o protocolo DIGITAL SE / normal
  --list              mostra se o display foi detectado
  --test              teste visual: conta números, enche a barra, termina em 95 °C com alarme
  --dry-run           não mexe no dispositivo, só imprime os pacotes
  -V, --version
```

As opções da linha de comando têm prioridade sobre o arquivo de configuração. Exemplos:

```bash
deepcool-ak500s --list                          # o display está aí?
sudo systemctl stop deepcool-ak500s
deepcool-ak500s --test                          # funciona sem sudo graças à regra udev
deepcool-ak500s -m usage -u 500                 # uso da CPU, duas vezes por segundo
sudo systemctl start deepcool-ak500s
```

## Atualizar

```bash
cd deepcool-ak500s-linux
git pull
sudo sh install.sh
```

O seu `/etc/deepcool-ak500s.conf` é mantido.

## Desinstalar

```bash
sudo sh install.sh --uninstall
sudo rm /etc/deepcool-ak500s.conf    # opcional: apaga também as configurações
```

Depois de desinstalar, o display deixa de ser atualizado.

## Solução de problemas

**`No supported DeepCool display found`**
- Rode `lsusb | grep 3633`. Se não aparecer nada, o sistema não está vendo o display: confira se o
  cabo está num header USB 2.0 interno e se esse header está ativado na BIOS.

**O display não mostra nada / não muda**
- Veja os logs (`journalctl -u deepcool-ak500s -b`).
- Rode o teste: `sudo systemctl stop deepcool-ak500s && deepcool-ak500s --test`.
- Se o teste não mudar a tela, tente `deepcool-ak500s --test --se` e depois `--no-se`.
  Se um deles funcionar, coloque `se = true` ou `se = false` no arquivo de configuração.

**A temperatura fica sempre em 0**
- O driver do sensor da CPU não está carregado. Carregue com `sudo modprobe k10temp` (AMD) ou
  `sudo modprobe coretemp` (Intel).
- Para carregar em todo boot: `echo k10temp | sudo tee /etc/modules-load.d/k10temp.conf` (systemd)
  ou adicione em `/etc/modules` (Alpine, Debian sem systemd).

**Temperatura alta demais num Ryzen mais antigo**
- Alguns Ryzen (1ª geração e Threadripper) somam um offset no `Tctl`. O driver prefere o `Tdie`
  quando o kernel oferece. Você também pode escolher o sensor com `sensor =` (o comando `sensors`,
  do pacote `lm_sensors`, lista todos).

**`Permission denied on /dev/hidrawN`** ao rodar à mão
- A regra udev só dá acesso ao usuário logado na tela local. Por SSH, ou sem udev (por exemplo
  Alpine com `mdev`), use `sudo`. O serviço sempre roda como root.

**O serviço não inicia no Fedora/RHEL (SELinux)**
- Rode `sudo restorecon -Fv /usr/local/bin/deepcool-ak500s` e reinicie. Isso acontece se o arquivo
  foi copiado com `cp` da sua pasta pessoal em vez de usar o instalador.

**Os números pararam de mudar**
- Provavelmente o serviço parou. Confira `systemctl status deepcool-ak500s` e os logs.

## Como funciona

```
 /sys/class/hwmon (k10temp, coretemp…) ──► temperatura ─┐
 /proc/stat ────────────────────────────► uso da CPU ───┤
                                                        ▼
                                           deepcool-ak500s (Python)
                                                        │ relatório HID de 64 bytes, a cada segundo
                                                        ▼
 /sys/class/hidraw  ── acha 3633:0004 ──►    /dev/hidrawN  ──► USB ──► display do cooler
```

1. **Encontrar o display.** Procura em `/sys/class/hidraw/*/device/uevent` o vendor ID `3633` da
   DeepCool e um product ID suportado, e lê o nome do produto USB para detectar a versão SE.
2. **Ler a CPU.** A temperatura vem do driver hwmon da sua CPU (`Tdie`, `Tctl` ou `Package id 0`);
   o uso vem da diferença entre duas leituras do `/proc/stat`.
3. **Falar com o display.** O display é um dispositivo USB HID padrão, então o kernel já o expõe
   como `/dev/hidrawN`. O driver escreve um relatório de 64 bytes por segundo com o modo, os três
   dígitos, o nível da barra e o alarme. Por isso não é preciso módulo de kernel.
4. **Se recuperar.** Se uma escrita falhar (cabo desconectado, suspensão), fecha o dispositivo e
   procura de novo.

O formato byte a byte está em [docs/protocol.md](docs/protocol.md) (em inglês).

## Instalação manual

Se preferir não usar o instalador:

```bash
sudo install -m 755 deepcool_ak500s.py /usr/local/bin/deepcool-ak500s
sudo install -m 644 config/deepcool-ak500s.conf /etc/deepcool-ak500s.conf
sudo install -m 644 udev/99-deepcool-ak500s.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw
```

Depois, o serviço do seu sistema de init (troque `@BINDIR@` por `/usr/local/bin`):

```bash
# systemd
sed 's|@BINDIR@|/usr/local/bin|' init/systemd/deepcool-ak500s.service | sudo tee /etc/systemd/system/deepcool-ak500s.service
sudo systemctl daemon-reload && sudo systemctl enable --now deepcool-ak500s

# OpenRC
sed 's|@BINDIR@|/usr/local/bin|' init/openrc/deepcool-ak500s | sudo tee /etc/init.d/deepcool-ak500s
sudo chmod +x /etc/init.d/deepcool-ak500s && sudo rc-update add deepcool-ak500s default && sudo rc-service deepcool-ak500s start

# runit (Void)
sudo mkdir -p /etc/sv/deepcool-ak500s
sed 's|@BINDIR@|/usr/local/bin|' init/runit/run | sudo tee /etc/sv/deepcool-ak500s/run
sudo chmod +x /etc/sv/deepcool-ak500s/run && sudo ln -s /etc/sv/deepcool-ak500s /var/service/
```

### NixOS

Copie o `deepcool_ak500s.py` para junto do seu `configuration.nix` e adicione:

```nix
{ pkgs, ... }:
{
  services.udev.extraRules = ''
    SUBSYSTEM=="hidraw", ATTRS{idVendor}=="3633", ATTRS{idProduct}=="000[1-4]", MODE="0660", TAG+="uaccess"
  '';

  environment.etc."deepcool-ak500s.conf".text = ''
    mode = auto
    alarm = true
  '';

  systemd.services.deepcool-ak500s = {
    description = "DeepCool AK500S DIGITAL status display";
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      ExecStart = "${pkgs.python3}/bin/python3 ${./deepcool_ak500s.py} --config /etc/deepcool-ak500s.conf";
      Restart = "on-failure";
    };
  };
}
```

Depois `sudo nixos-rebuild switch`. (Ainda não testado no NixOS.)

## Desenvolvimento

```text
deepcool_ak500s.py          o driver (arquivo único)
config/                     configuração padrão
udev/                       regra udev
init/systemd|openrc|runit/  arquivos de serviço (o instalador preenche o @BINDIR@)
install.sh                  instalador em sh POSIX
tests/                      testes unitários, sem precisar do hardware
docs/protocol.md            protocolo USB
```

```bash
python3 -m unittest discover -s tests -v                       # testes (sysfs falso, sem dispositivo)
python3 deepcool_ak500s.py --config /dev/null --dry-run -m auto # imprime os pacotes em vez de enviar
DESTDIR=/tmp/stage sh install.sh --init openrc                  # testa o instalador sem mexer no sistema
```

A cada push, o CI roda os testes em várias versões do Python, o ShellCheck nos scripts e uma
instalação simulada para cada sistema de init.

Contribuições são bem-vindas, principalmente relatos de teste dos modelos 🟡.

## Créditos e licença

- Feito por **Rafael Dantas** ([@orafaeldantas](https://github.com/orafaeldantas)).
- Protocolo USB mapeado pelo projeto [deepcool-digital-linux](https://github.com/Nortank12/deepcool-digital-linux)
  (Nortank12 e colaboradores).
- Este projeto é licenciado sob a [GNU GPL v3.0 ou posterior](LICENSE).
- Sem vínculo com a DeepCool nem endosso dela. "DeepCool" e "AK500S DIGITAL" são marcas do seu dono.
