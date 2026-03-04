#!/usr/bin/env python3
"""
Geekbot Monthly Report Fetcher
Busca os reports do mês atual do Geekbot e gera CSV de tarefas.

================================================================================
CONFIGURAÇÃO INICIAL
================================================================================

    # 1. Configure sua API key:
    export GEEKBOT_API_KEY="sua_api_key"

    # 2. Descubra seu user_id:
    python geekbot-report.py --list-members

    # 3. Configure seu user_id:
    export GEEKBOT_USER_ID="seu_user_id"

    Obtenha sua API key em: https://geekbot.com/dashboard/api-webhooks

================================================================================
EXEMPLOS DE USO
================================================================================

    # Ver seus reports do mês atual (terminal)
    python geekbot-report.py

    # Gerar CSV com tarefas do mês atual
    python geekbot-report.py --csv

    # Gerar CSV com nome personalizado
    python geekbot-report.py --csv -o minhas-tarefas.csv

    # Reports de um mês específico
    python geekbot-report.py --month 2                  # Fevereiro do ano atual
    python geekbot-report.py --month 1 --year 2025      # Janeiro de 2025
    python geekbot-report.py -m 12 -y 2024              # Dezembro de 2024

    # Ver reports de todos os usuários (não só seus)
    python geekbot-report.py --all

    # Filtrar por standup específico
    python geekbot-report.py --standup-id 123

    # Listar standups disponíveis
    python geekbot-report.py --list-standups

    # Listar membros (para descobrir user_id)
    python geekbot-report.py --list-members

    # Output em JSON
    python geekbot-report.py --json

    # Passar credenciais diretamente (sem env vars)
    python geekbot-report.py --api-key "key" --user-id "id"

================================================================================
PARÂMETROS
================================================================================

    --api-key           API key do Geekbot (ou use GEEKBOT_API_KEY env var)
    --user-id, -u       Seu user_id do Geekbot (ou use GEEKBOT_USER_ID env var)
    --month, -m         Mês para buscar reports (1-12). Padrão: mês atual
    --year, -y          Ano para buscar reports. Padrão: ano atual
    --standup-id, -s    ID do standup específico para filtrar
    --list-standups     Lista todos os standups disponíveis
    --list-members      Lista todos os membros (para descobrir seu user_id)
    --all, -a           Busca reports de todos os usuários, não só seus
    --json              Exibe output em formato JSON
    --csv               Gera CSV com tarefas por dia (dias sem report = MISSING GEEKBOT ENTRY)
    --output, -o        Nome do arquivo CSV de saída (padrão: task-sheet.csv)

================================================================================
"""

import argparse
import csv
import os
import re
import sys
from datetime import datetime, timedelta
from calendar import monthrange
import requests
from typing import Optional

BASE_URL = "https://api.geekbot.com/v1"

# Padrões para identificar a pergunta "What have you done"
DONE_QUESTION_PATTERNS = [
    "what have you done",
    "what did you do",
    "o que você fez",
    "what you done",
    "accomplished",
    "completed",
]


def get_api_key(args_api_key: Optional[str] = None) -> str:
    """Obtém a API key dos argumentos ou variável de ambiente."""
    api_key = args_api_key or os.environ.get("GEEKBOT_API_KEY")
    if not api_key:
        print("Erro: API key não encontrada.")
        print("Configure via: export GEEKBOT_API_KEY='sua_key'")
        print("Ou use: python geekbot-report.py --api-key 'sua_key'")
        print("\nObtenha sua API key em: https://geekbot.com/dashboard/api-webhooks")
        sys.exit(1)
    return api_key


def get_user_id(args_user_id: Optional[str] = None) -> Optional[str]:
    """Obtém o user_id dos argumentos ou variável de ambiente."""
    return args_user_id or os.environ.get("GEEKBOT_USER_ID")


def make_request(endpoint: str, api_key: str, params: dict = None) -> dict:
    """Faz uma requisição à API do Geekbot."""
    headers = {"Authorization": api_key}
    url = f"{BASE_URL}/{endpoint}"

    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 401:
        print("Erro: API key inválida ou expirada.")
        sys.exit(1)
    elif response.status_code == 403:
        print("Erro: Acesso negado. A API pode estar restrita a planos pagos.")
        sys.exit(1)
    elif response.status_code != 200:
        print(f"Erro na API: {response.status_code} - {response.text}")
        sys.exit(1)

    return response.json()


def get_month_timestamps(year: int = None, month: int = None) -> tuple[int, int]:
    """Retorna timestamps Unix do início e fim do mês especificado."""
    now = datetime.now()
    year = year or now.year
    month = month or now.month

    # Início do mês (00:00:00 do dia 1)
    start = datetime(year, month, 1, 0, 0, 0)

    # Fim do mês (23:59:59 do último dia)
    last_day = monthrange(year, month)[1]
    end = datetime(year, month, last_day, 23, 59, 59)

    return int(start.timestamp()), int(end.timestamp())


def format_timestamp(ts: int) -> str:
    """Formata um timestamp Unix para data legível."""
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")


def fetch_standups(api_key: str) -> list:
    """Busca todos os standups disponíveis."""
    return make_request("standups/", api_key)


def fetch_reports(api_key: str, standup_id: int = None, user_id: str = None, after: int = None, before: int = None) -> list:
    """Busca reports com filtros opcionais."""
    params = {}
    if standup_id:
        params["standup_id"] = standup_id
    if user_id:
        params["user_id"] = user_id
    if after:
        params["after"] = after
    if before:
        params["before"] = before

    return make_request("reports/", api_key, params)


def extract_members_from_standups(standups: list) -> list:
    """Extrai membros únicos de todos os standups."""
    members = {}
    for s in standups:
        for user in s.get("users", []):
            user_id = user.get("id")
            if user_id and user_id not in members:
                members[user_id] = {
                    "id": user_id,
                    "name": user.get("realname", "N/A"),
                    "username": user.get("username", "N/A"),
                    "email": user.get("email", "N/A"),
                }
    return list(members.values())


def print_members(members: list):
    """Exibe lista de membros."""
    print("\n" + "=" * 60)
    print("MEMBROS DISPONÍVEIS")
    print("=" * 60)
    print("\nEncontre seu usuário e configure:")
    print("  export GEEKBOT_USER_ID='seu_id_aqui'\n")

    for m in sorted(members, key=lambda x: x.get("name", "")):
        print(f"  ID: {m['id']}")
        print(f"  Nome: {m['name']}")
        print(f"  Username: {m['username']}")
        print(f"  Email: {m['email']}")
        print("-" * 40)


def get_actual_work_date(report_date: datetime) -> datetime:
    """
    Calcula a data real em que o trabalho foi feito.

    O campo "What have you done since last report" representa trabalho do dia anterior.
    - Se o report é de segunda-feira (weekday=0), o trabalho foi feito na sexta-feira.
    - Caso contrário, o trabalho foi feito no dia anterior.
    """
    weekday = report_date.weekday()

    if weekday == 0:  # Segunda-feira
        # Trabalho foi feito na sexta-feira (3 dias antes)
        return report_date - timedelta(days=3)
    else:
        # Trabalho foi feito no dia anterior
        return report_date - timedelta(days=1)


def is_done_question(question_text: str) -> bool:
    """Verifica se a pergunta é sobre o que foi feito."""
    question_lower = question_text.lower()
    return any(pattern in question_lower for pattern in DONE_QUESTION_PATTERNS)


def parse_tasks_from_answer(answer: str) -> list:
    """
    Extrai tarefas individuais de uma resposta.
    Tenta identificar listas (com -, *, números) ou separa por quebras de linha.
    """
    if not answer or answer.strip() in ["", "-", "N/A", "n/a", "none", "Nothing"]:
        return []

    tasks = []
    lines = answer.strip().split("\n")

    for line in lines:
        # Remove marcadores de lista comuns
        cleaned = re.sub(r'^[\s]*[-*•]\s*', '', line)
        cleaned = re.sub(r'^[\s]*\d+[.)]\s*', '', cleaned)
        cleaned = cleaned.strip()

        if cleaned and len(cleaned) > 1:
            tasks.append(cleaned)

    # Se não encontrou tarefas separadas, usa a resposta inteira
    if not tasks and answer.strip():
        tasks = [answer.strip()]

    return tasks


def get_workdays_in_month(year: int, month: int) -> list:
    """
    Retorna lista de todos os dias úteis (segunda a sexta) do mês.
    Retorna strings no formato YYYY-MM-DD (para ordenação interna).
    """
    workdays = []
    last_day = monthrange(year, month)[1]

    for day in range(1, last_day + 1):
        date = datetime(year, month, day)
        # 0=segunda, 4=sexta (dias úteis: 0-4)
        if date.weekday() < 5:
            workdays.append(date.strftime("%Y-%m-%d"))

    return workdays


def format_date_american(date_str: str) -> str:
    """
    Converte data de YYYY-MM-DD para formato americano com dia da semana.
    Ex: "2026-03-02" -> "Mon, 03-02-2026"
    """
    date = datetime.strptime(date_str, "%Y-%m-%d")
    return date.strftime("%a, %m-%d-%Y")


def generate_task_csv(reports: list, output_file: str, year: int = None, month: int = None):
    """
    Gera um CSV com Date e Task baseado nos reports.

    A data é calculada considerando que "What have you done"
    representa trabalho do dia anterior (ou sexta para segundas).
    Filtra para incluir apenas datas dentro do mês especificado.
    Dias úteis sem report são marcados como "MISSING GEEKBOT ENTRY".
    """
    now = datetime.now()
    year = year or now.year
    month = month or now.month

    tasks_by_date = {}

    for report in reports:
        ts = report.get("timestamp", 0)
        report_date = datetime.fromtimestamp(ts)

        # Procura a pergunta "What have you done"
        questions = report.get("questions", [])
        for q in questions:
            question_text = q.get("question", "")
            answer = q.get("answer", "")

            if is_done_question(question_text):
                # Calcula a data real do trabalho
                work_date = get_actual_work_date(report_date)

                # Filtra apenas datas dentro do mês solicitado
                if work_date.year != year or work_date.month != month:
                    continue

                date_str = work_date.strftime("%Y-%m-%d")

                # Extrai tarefas da resposta
                tasks = parse_tasks_from_answer(answer)

                if date_str not in tasks_by_date:
                    tasks_by_date[date_str] = []
                tasks_by_date[date_str].extend(tasks)

    # Obtém todos os dias úteis do mês
    workdays = get_workdays_in_month(year, month)

    # Filtra dias futuros (não inclui dias que ainda não aconteceram)
    today_str = now.strftime("%Y-%m-%d")
    workdays = [d for d in workdays if d <= today_str]

    # Adiciona MISSING GEEKBOT ENTRY para dias úteis sem report
    missing_days = 0
    for workday in workdays:
        if workday not in tasks_by_date:
            tasks_by_date[workday] = ["MISSING GEEKBOT ENTRY"]
            missing_days += 1

    # Escreve o CSV (ordenado por data decrescente)
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Task"])

        for date_str in sorted(tasks_by_date.keys(), reverse=True):
            tasks = tasks_by_date[date_str]
            # Formata data no estilo americano: "Mon, 03-02-2026"
            formatted_date = format_date_american(date_str)
            if len(tasks) == 1:
                # Uma única tarefa, sem bullet
                writer.writerow([formatted_date, tasks[0]])
            else:
                # Múltiplas tarefas, com bullets
                task_list = "\n".join(f"- {task}" for task in tasks)
                writer.writerow([formatted_date, task_list])

    # Conta estatísticas
    total_tasks = sum(len(tasks) for tasks in tasks_by_date.values() if tasks != ["MISSING GEEKBOT ENTRY"])
    total_days = len(tasks_by_date) - missing_days

    return total_tasks, total_days, missing_days


def print_standups(standups: list):
    """Exibe lista de standups disponíveis."""
    print("\n" + "=" * 60)
    print("STANDUPS DISPONÍVEIS")
    print("=" * 60)

    for s in standups:
        print(f"\nID: {s.get('id')}")
        print(f"Nome: {s.get('name', 'N/A')}")
        print(f"Canal: {s.get('channel', 'N/A')}")

        questions = s.get("questions", [])
        if questions:
            print("Perguntas:")
            for q in questions:
                print(f"  - [{q.get('id')}] {q.get('text', 'N/A')}")

        users = s.get("users", [])
        if users:
            print(f"Participantes: {len(users)}")
        print("-" * 40)


def print_reports(reports: list, month_name: str, show_author: bool = False):
    """Exibe os reports do mês."""
    print("\n" + "=" * 60)
    print(f"REPORTS DE {month_name.upper()}")
    print(f"Total: {len(reports)} reports")
    print("=" * 60)

    if not reports:
        print("\nNenhum report encontrado para este período.")
        return

    # Agrupa por data
    reports_by_date = {}
    for r in reports:
        ts = r.get("timestamp", 0)
        date_key = datetime.fromtimestamp(ts).strftime("%d/%m/%Y")
        if date_key not in reports_by_date:
            reports_by_date[date_key] = []
        reports_by_date[date_key].append(r)

    # Ordena por data (mais recente primeiro)
    for date_key in sorted(reports_by_date.keys(), reverse=True):
        print(f"\n{date_key}")
        print("-" * 40)

        for report in reports_by_date[date_key]:
            ts = report.get("timestamp", 0)
            time_str = datetime.fromtimestamp(ts).strftime("%H:%M")

            # Informações do autor
            member = report.get("member", {})
            author_name = member.get("realname", member.get("username", "Desconhecido"))

            if show_author:
                print(f"\n[{time_str}] {author_name}")
            else:
                print(f"\n[{time_str}]")

            questions = report.get("questions", [])
            for q in questions:
                question_text = q.get("question", "Pergunta")
                answer = q.get("answer", "Sem resposta")
                print(f"\n  Q: {question_text}")
                print(f"  A: {answer}")

            print()


def main():
    parser = argparse.ArgumentParser(
        description="Busca reports do Geekbot do mês atual.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  # Primeiro, descubra seu user_id:
  python geekbot-report.py --list-members

  # Configure e busque SEUS reports:
  export GEEKBOT_USER_ID="seu_id"
  python geekbot-report.py

  # Ou passe diretamente:
  python geekbot-report.py --user-id "seu_id"

  # Outros exemplos:
  python geekbot-report.py --month 2              # Reports de fevereiro
  python geekbot-report.py --month 1 --year 2025  # Janeiro de 2025
  python geekbot-report.py --list-standups        # Lista standups
  python geekbot-report.py --standup-id 123       # Standup específico
  python geekbot-report.py --all                  # Reports de todos (não só seus)
  python geekbot-report.py --csv                  # Gera task-sheet.csv
  python geekbot-report.py --csv -o tarefas.csv   # CSV com nome personalizado
        """
    )

    parser.add_argument(
        "--api-key",
        help="API key do Geekbot (ou use GEEKBOT_API_KEY env var)"
    )
    parser.add_argument(
        "--user-id", "-u",
        help="Seu user_id do Geekbot (ou use GEEKBOT_USER_ID env var)"
    )
    parser.add_argument(
        "--month", "-m",
        type=int,
        help="Mês para buscar reports (1-12). Padrão: mês atual"
    )
    parser.add_argument(
        "--year", "-y",
        type=int,
        help="Ano para buscar reports. Padrão: ano atual"
    )
    parser.add_argument(
        "--standup-id", "-s",
        type=int,
        help="ID do standup específico para filtrar"
    )
    parser.add_argument(
        "--list-standups",
        action="store_true",
        help="Lista todos os standups disponíveis"
    )
    parser.add_argument(
        "--list-members",
        action="store_true",
        help="Lista todos os membros (para descobrir seu user_id)"
    )
    parser.add_argument(
        "--all", "-a",
        action="store_true",
        help="Busca reports de todos os usuários, não só seus"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Exibe output em formato JSON"
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Gera CSV com tarefas por dia (task-sheet.csv)"
    )
    parser.add_argument(
        "--output", "-o",
        default="task-sheet.csv",
        help="Nome do arquivo CSV de saída (padrão: task-sheet.csv)"
    )

    args = parser.parse_args()
    api_key = get_api_key(args.api_key)

    # Lista membros se solicitado
    if args.list_members:
        standups = fetch_standups(api_key)
        members = extract_members_from_standups(standups)
        if args.json:
            import json
            print(json.dumps(members, indent=2, ensure_ascii=False))
        else:
            print_members(members)
        return

    # Lista standups se solicitado
    if args.list_standups:
        standups = fetch_standups(api_key)
        if args.json:
            import json
            print(json.dumps(standups, indent=2, ensure_ascii=False))
        else:
            print_standups(standups)
        return

    # Obtém user_id (a menos que --all seja especificado)
    user_id = None
    if not args.all:
        user_id = get_user_id(args.user_id)
        if not user_id:
            print("AVISO: user_id não configurado. Buscando reports de TODOS os usuários.")
            print("Para buscar apenas SEUS reports, configure:")
            print("  1. Execute: python geekbot-report.py --list-members")
            print("  2. Encontre seu ID na lista")
            print("  3. Configure: export GEEKBOT_USER_ID='seu_id'")
            print("\nOu use --all para buscar de todos intencionalmente.\n")

    # Define período do mês
    now = datetime.now()
    year = args.year or now.year
    month = args.month or now.month

    if month < 1 or month > 12:
        print("Erro: Mês deve estar entre 1 e 12")
        sys.exit(1)

    after_ts, before_ts = get_month_timestamps(year, month)
    month_name = datetime(year, month, 1).strftime("%B %Y")

    filter_info = f"usuário {user_id}" if user_id else "todos os usuários"
    print(f"\nBuscando reports de {month_name}...")
    print(f"Período: {format_timestamp(after_ts)} até {format_timestamp(before_ts)}")
    print(f"Filtro: {filter_info}")

    # Busca reports
    reports = fetch_reports(
        api_key,
        standup_id=args.standup_id,
        user_id=user_id,
        after=after_ts,
        before=before_ts
    )

    if args.csv:
        # Gera CSV de tarefas (filtrando apenas datas dentro do mês)
        total_tasks, total_days, missing_days = generate_task_csv(reports, args.output, year, month)
        print(f"\nCSV gerado: {args.output}")
        print(f"Total: {total_tasks} tarefas em {total_days} dias")
        if missing_days > 0:
            print(f"Dias úteis sem report: {missing_days} (marcados como MISSING GEEKBOT ENTRY)")
    elif args.json:
        import json
        print(json.dumps(reports, indent=2, ensure_ascii=False))
    else:
        # Mostra autor apenas se buscando de todos
        show_author = not user_id or args.all
        print_reports(reports, month_name, show_author=show_author)

    print("\nConcluído!")


if __name__ == "__main__":
    main()
