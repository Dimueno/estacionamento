[![Português](https://img.shields.io/badge/Ler_em-Português-009C3B?style=flat)](README.md)

# 🅿 Parking Lot Management System (Desktop)

Desktop system for managing **a single parking lot**, installable on Windows, with a local SQLite database.
A portfolio project with **real business rules** and a layered architecture: the **business core depends on neither the UI nor the database**, so it can be reused as-is in a web version.

> The interface is in **Brazilian Portuguese** (plates, CPF/CNPJ, Pix and NFS-e are Brazilian), so the screenshots below show the Portuguese UI.

![Lot](docs/prints/02-patio.png)

## Features

| # | Feature | Details |
|---|---------|---------|
| 1 | **Main page ("Pátio")** | Entry with **the plate only**; after *Registrar entrada* the service choice (Hourly · Daily · Monthly) appears inside the same card. Exit by plate or by **QR Code / barcode reader**. Live list of parked vehicles with **filters** (text, service, time parked, with/without registration) |
| 2 | **Internet time** | The clock is synchronized with world time (reads the `Date` header of google/cloudflare/microsoft; nothing is sent). Falls back to the computer clock offline |
| 3 | **Customers** | Name, birth date, contact, e-mail, sex and **unlimited plates**. Typing an unregistered plate asks whether to register the customer. Everything in UPPERCASE (except e-mail), **CPF** check digits, live masks for date/phone, age warnings |
| 4 | **Hourly, daily, monthly** | Chosen at entry. Daily and monthly require a registered customer; monthly requires a plan with fixed monthly payment (overdue highlighted, optional entry block) |
| 5 | **Billing rules** | Hourly has **no tolerance**: the first hour is due at entry. *Full hour* mode charges every started hour; *fraction* mode (10/15/20/30 min) closes the first hour and then charges proportional fractions of the additional-hour price. Daily uses a configurable tolerance |
| 6 | **Loyalty discount** | N uses in the month → X% off; works for hourly (counted by plate), daily and monthly; each category can be switched on/off |
| 7 | **Payment at exit** | **Cash** (amount received → change), **Pix** (BR Code QR + copy-and-paste), **card** (debit/credit + authorization; standalone terminal or simulated TEF). The **operator name** and the optional **company logo** are printed on receipts |
| 8 | **Invoice (NFS-e)** | "Customer wants an invoice" opens a validated taker form with **CEP lookup** (ViaCEP/BrasilAPI). Runs in **test mode (simulated, no fiscal value)**, with ports ready for real providers. If the issuer fails the invoice stays PENDING and the exit is still recorded |
| 9 | **Saved invoice customers** | Whoever asks for an invoice is saved (CPF/CNPJ is the key, no duplicates) and **linked to the plate**: next time the same plate leaves, the form is pre-filled. The dialog has a search box (name, CPF/CNPJ, plate) and a **＋ Novo cadastro** button |
| 10 | **Reprint (2nd copy)** | *Caixa › 2ª via (recibo / nota)*: filter by **name or plate** and period, then reprint the **receipt** (marked *2ª VIA*, original operator) or the **invoice** (offers to issue one if the sale had none) |
| 11 | **Thermal receipts** | On-screen preview and Print: lot data, **highlighted plate**, QR Code, ESC/POS (58/80 mm), text-file output for testing |
| 12 | **Per-user cash register** | Must be opened at the first login of the day; closing compares counted vs expected; **permanent history** of every register with each entry (plate, customer, payment) |
| 13 | **Profiles** | Administrator (everything) and regular user (entry/exit, customers, own register) |
| 14 | **Reports** | Revenue by period/customer type and occupancy by hour, exportable to **CSV/XLSX** |
| 15 | **Backups** | One-click backup, validated **restore** with safety copy, and an **automatic backup on every exit** with a progress bar, the saved path and an *Encerrar* button (keeps the 30 latest) |
| 16 | **Password recovery** | One-time 16-character recovery code (hashed; locked after 5 wrong tries), admin reset, local last-resort reset. **Eye icon** to show typed passwords and live confirmation when typing twice |
| 17 | **Safe updates** | Data lives outside the program; schema upgrades are automatic after a backup (v1 → v5 migrations) |
| 18 | **Windows installer** | Wizard with usage tips, desktop/Start Menu shortcuts, optional autostart and a full **uninstaller** (files, shortcuts, registry and, optionally, data) |

Security and quality: **scrypt** password hashes with salt, forced change of the provisional password, plate validation (old `ABC-1234` and Mercosul `ABC1D23`), money in `Decimal`, transactional writes, 167 automated tests.

## Installation (end users)

Build **`Instalar_Estacionamento.exe`** with `scripts\gerar_instalador.ps1` (see *Run from source*) and double-click it; the installer binary is not stored in the repository. A plan for a small installer that downloads the program from a Release is in [docs/INSTALADOR-ONLINE.md](docs/INSTALADOR-ONLINE.md) (Portuguese). **No Python and no administrator rights needed**: it installs per user into `%LOCALAPPDATA%\Programs\Estacionamento`.

| 1. Welcome | 2. License | 3. Options |
|---|---|---|
| ![Welcome](docs/prints/20-instalador-boas-vindas.png) | ![License](docs/prints/21-instalador-licenca.png) | ![Options](docs/prints/22-instalador-opcoes.png) |

| 4. Installing (with usage tips) | 5. Done |
|---|---|
| ![Progress](docs/prints/23-instalador-progresso.png) | ![Done](docs/prints/24-instalador-concluido.png) |

1. Run the installer (Windows *SmartScreen* may warn because the file is not code-signed: *More info › Run anyway*).
2. Accept the license and pick the destination folder (or keep the default).
3. Choose: **desktop shortcut**, **Start Menu shortcuts** (program and uninstaller), **start with Windows**, **open when finished**.
4. Click **Install**. While files are copied the wizard shows **usage tips** (first login, cash register, entry/exit, invoices, backups).
5. Open **Estacionamento**. First login: **`admin` / `admin123`** (a password change is required).

**Updating:** run the newer installer over the old one; the program is replaced and **your data is kept** (`%LOCALAPPDATA%\Estacionamento`).

### Uninstalling (removes everything)
* **Windows Settings › Apps › Estacionamento › Uninstall**, or the **Desinstalar Estacionamento** Start Menu shortcut, or `Desinstalar.exe` in the program folder (silent mode: `Desinstalar.exe --silencioso`, add `--manter-dados` to keep the database).
* Removes the program, the uninstaller, shortcuts, the autostart entry and **all registry keys**. A checkbox, ticked by default, also deletes **your data** (database, backups, receipts, logo); untick it to keep them.

## User guide

1. **Sign in** with `admin` / `admin123` and change the password. Create one user per operator in *Configurações › Usuários*.
2. **Configure** (admin): company data, prices, hourly mode (full hour or 15/20/30-min fractions), loyalty discounts, logo, printer/reader, and *Pagamentos e fiscal* (Pix key, invoice).
3. **Open the cash register** at the first login of the day, entering the initial change.
4. **Entry:** on **Pátio** type the plate, click *Registrar entrada* and choose **Hourly**, **Daily** or **Monthly** in the card. An entry receipt with a **QR Code** is issued.
5. **Exit:** pick the plate (or scan the ticket), click *Registrar saída*, check the amount and pay by **cash** (change is shown), **Pix** (QR + copy-and-paste) or **card**. Tick *Cliente quer nota fiscal* if needed.
6. **Invoice:** **search a saved customer** (name, CPF/CNPJ or plate) or click **＋ Novo cadastro**; the CEP fills the address. The customer is saved for the next time the same plate leaves.
7. **Reprint:** **Caixa › 2ª via (recibo / nota)** — filter by name or plate, select the sale and reprint the receipt or the invoice.
8. **Close the register** at the end of the shift (*Caixa › Fechar caixa*); everything goes to the permanent history.
9. **Reports and backups:** export CSV/XLSX in *Relatórios*; manage backups in *Configurações › Backup e atualização*. An automatic backup is made whenever you close the program.

## Billing rules

* **Hourly**: no tolerance, no free period. *Full hour*: `first hour + (started hours − 1) × additional hour` (1h05 with 8/8 → 16). *Fractions*: the first hour is closed at entry, then each started fraction costs `additional hour × fraction/60` (30 min with 8/8: 8 → 12 at 1h01 → 16 at 1h31).
* **Daily**: `days = ceil((stay − tolerance) / 24 h)`, minimum 1, times the daily rate.
* **Monthly**: nothing at exit; paying settles the oldest due date and moves it one month ahead.

## Real vs simulated: Pix, card and invoice

| Feature | Today | For production |
|---|---|---|
| **Pix** | BR Code QR with the configured key; payment confirmed by hand | PSP/bank charge API + confirmation **webhook** |
| **Card** | Standalone terminal (typed authorization) or simulator | Integrated **TEF** (Stone, Cielo, Rede, Paygo, SiTef) |
| **Invoice** | Simulated, **no fiscal value** | NFS-e (service, LC 116 item 11.01) via digital certificate + provider (Nuvem Fiscal, Focus NFe, eNotas…) |

All three sit behind ports (`ProvedorPix`, `ProvedorCartao`, `EmissorNotaFiscal`): swapping the simulator for a real provider does not touch rules or screens.

## Architecture

`interface → nucleo ← infraestrutura`. `src/estacionamento/nucleo` holds entities, rules, ports (`typing.Protocol`) and use-case services in pure Python; `infraestrutura` implements the ports (SQLite, hashing, ESC/POS printing, clock, CEP lookup, CSV/XLSX, payment simulators); `interface` is the Tkinter UI; `composicao.py` wires everything. `src/estacionamento/instalador.py` is the installer/uninstaller (entry point `instalador/instalar.py`); the uninstaller is a copy of the program itself running in uninstall mode.

## Run from source (development)

```powershell
py -m venv .venv; .venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
py iniciar.py                                  # first login: admin / admin123 (password change is required)
py scripts/popular_dados_exemplo.py            # optional sample data (--complementar adds a regular user + today's stays without deleting anything)
py -m pytest                                   # 167 tests
powershell -ExecutionPolicy Bypass -File scripts\gerar_executavel.ps1   # dist\Estacionamento.exe
powershell -ExecutionPolicy Bypass -File scripts\gerar_instalador.ps1   # dist\Instalar_Estacionamento.exe
```

The database is created automatically on first run in `%LOCALAPPDATA%\Estacionamento` (override with the `ESTACIONAMENTO_DADOS` environment variable). Sample-data credentials (`admin`, `operador`, `atendente`) are for demonstration only.

## Screens

| | |
|---|---|
| ![Login](docs/prints/01-login.png) **Login** | ![Lot](docs/prints/02-patio.png) **Lot: plate-only entry, exit, live list** |
| ![Service](docs/prints/03-patio-servico.png) **Service chosen at entry** | ![Customer](docs/prints/04-cadastro-cliente.png) **Customer form** |
| ![Entry receipt](docs/prints/05-recibo-entrada.png) **Entry receipt with QR Code** | ![Cash](docs/prints/06-saida-dinheiro-troco.png) **Exit: cash with change** |
| ![Pix](docs/prints/06b-saida-pix-qrcode.png) **Exit: Pix QR Code** | ![Card](docs/prints/06c-saida-cartao.png) **Exit: card** |
| ![Exit receipt](docs/prints/07-recibo-saida.png) **Exit receipt** | ![Invoice](docs/prints/07b-nota-fiscal-tomador.png) **Invoice customer: search, saved data, new** |
| ![Reader](docs/prints/08-leitor.png) **QR/barcode reader** | ![Customers](docs/prints/09-clientes.png) **Customers** |
| ![Cash register](docs/prints/10-caixa.png) **Cash register** | ![2nd copy](docs/prints/19-caixa-segunda-via.png) **2nd copy of receipts/invoices** |
| ![History](docs/prints/15-caixa-historico.png) **Permanent register history** | ![Reports](docs/prints/11-relatorios.png) **Reports** |
| ![Settings](docs/prints/12-configuracoes.png) **Settings** | ![Prices](docs/prints/13-config-precos-descontos.png) **Prices and loyalty discounts** |
| ![Printing](docs/prints/14-config-impressao.png) **Printing and reader** | ![Fiscal](docs/prints/18-config-pagamentos-fiscal.png) **Payments and fiscal** |
| ![Users](docs/prints/16-config-usuarios.png) **Users** | ![Backup](docs/prints/17-config-backup.png) **Backup and update** |

### License
MIT — see [LICENSE](LICENSE).

### Developer contact
[![WhatsApp](https://img.shields.io/badge/WhatsApp-25D366?style=flat&logo=whatsapp&logoColor=white)](https://wa.me/5531999791000)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://linkedin.com/in/nanndocruz)
[![Gmail](https://img.shields.io/badge/Gmail-EA4335?style=flat&logo=gmail&logoColor=white)](mailto:fernandocruzreis@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/Dimueno)

---
© 2026 Fernando Cruz · [GitHub](https://github.com/Dimueno)
