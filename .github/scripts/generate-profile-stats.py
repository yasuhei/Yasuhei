import json
import os
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape


def graphql(query, **variables):
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        command.extend(["-f", f"{key}={value}"])
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    return json.loads(result.stdout)["data"]


login = os.environ["GITHUB_REPOSITORY_OWNER"]
summary = graphql(
    """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection { contributionYears }
        pullRequests { totalCount }
        issues { totalCount }
      }
    }
    """,
    login=login,
)["user"]

commits = 0
for year in summary["contributionsCollection"]["contributionYears"]:
    data = graphql(
        """
        query($login: String!, $from: DateTime!, $to: DateTime!) {
          user(login: $login) {
            contributionsCollection(from: $from, to: $to) {
              totalCommitContributions
            }
          }
        }
        """,
        login=login,
        **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"},
    )
    commits += data["user"]["contributionsCollection"]["totalCommitContributions"]

stars = 0
cursor = ""
while True:
    data = graphql(
        """
        query($login: String!, $cursor: String) {
          user(login: $login) {
            repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, privacy: PUBLIC) {
              nodes { isFork stargazerCount }
              pageInfo { hasNextPage endCursor }
            }
          }
        }
        """,
        login=login,
        **({"cursor": cursor} if cursor else {}),
    )
    repositories = data["user"]["repositories"]
    stars += sum(repo["stargazerCount"] for repo in repositories["nodes"] if not repo["isFork"])
    if not repositories["pageInfo"]["hasNextPage"]:
        break
    cursor = repositories["pageInfo"]["endCursor"]

rows = [
    ("Estrelas recebidas", stars),
    ("Commits (histórico)", commits),
    ("Pull requests", summary["pullRequests"]["totalCount"]),
    ("Issues", summary["issues"]["totalCount"]),
]
texts = "\n".join(
    f'<text x="25" y="{72 + i * 27}" fill="#38bdae">{escape(label)}</text>'
    f'<text x="300" y="{72 + i * 27}" fill="#70a5fd">{value}</text>'
    for i, (label, value) in enumerate(rows)
)
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="360" height="180" role="img" aria-labelledby="title">
<title id="title">Estatísticas públicas do GitHub de {escape(login)}</title>
<rect width="360" height="180" rx="5" fill="#1a1b27"/>
<g font-family="Segoe UI, Ubuntu, sans-serif" font-size="14" font-weight="600">
<text x="25" y="32" fill="#70a5fd" font-size="18">Estatísticas do GitHub</text>
{texts}
</g>
</svg>
"""
Path("profile").mkdir(exist_ok=True)
Path("profile/stats.svg").write_text(svg, encoding="utf-8")
