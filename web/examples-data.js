window.TASKAND_EXAMPLES = [
  {
    "id": "project",
    "label": "Projekt taskand + GitHub",
    "text": "Stworz projeckt taskand w organizacji {org} na github z redme.",
    "normalized": "Stwórz projekt taskand w organizacji {org} na GitHub z README.",
    "corrections": [
      {
        "from": "Stworz",
        "to": "Stwórz"
      },
      {
        "from": "projeckt",
        "to": "projekt"
      },
      {
        "from": "redme",
        "to": "README"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.create",
          "args": {
            "kind": "project",
            "name": "taskand",
            "title": "taskand.com",
            "spec": {
              "template": "taskand"
            }
          }
        },
        {
          "op": "git.commit",
          "args": {
            "ref": "artifact://taskand",
            "message": "taskand: initial project"
          }
        },
        {
          "op": "github.create",
          "args": {
            "ref": "artifact://taskand",
            "org": "{org}",
            "repo": "taskand",
            "visibility": "private"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "source",
    "label": "Najpierw tylko lokalnie",
    "text": "Przygotuj lokalny projekt taskand z README, bez publikowania.",
    "normalized": "Przygotuj lokalny projekt taskand z README, bez publikowania.",
    "corrections": [],
    "plan": {
      "steps": [
        {
          "op": "artifact.create",
          "args": {
            "kind": "project",
            "name": "taskand",
            "title": "taskand.com",
            "spec": {
              "template": "taskand"
            }
          }
        },
        {
          "op": "git.commit",
          "args": {
            "ref": "artifact://taskand",
            "message": "taskand: initial project"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "deck",
    "label": "Prezentacja · literówki",
    "text": "Zrob prezntacje o taskand na 5 slajdach.",
    "normalized": "Zrób prezentację o taskand na 5 slajdach.",
    "corrections": [
      {
        "from": "Zrob",
        "to": "Zrób"
      },
      {
        "from": "prezntacje",
        "to": "prezentację"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.create",
          "args": {
            "kind": "presentation",
            "name": "pitch",
            "title": "taskand.com / od zdania do systemu",
            "spec": {}
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "deckedit",
    "label": "Zmień tytuł",
    "text": "W prezntacji pitch zmien tytul na „System, który rozwijasz zdaniem”.",
    "normalized": "W prezentacji pitch zmień tytuł na „System, który rozwijasz zdaniem”.",
    "corrections": [
      {
        "from": "prezntacji",
        "to": "prezentacji"
      },
      {
        "from": "zmien",
        "to": "zmień"
      },
      {
        "from": "tytul",
        "to": "tytuł"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.update",
          "args": {
            "ref": "artifact://pitch",
            "title": "System, który rozwijasz zdaniem"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "dashboard",
    "label": "Dashboard z jawnego demo",
    "text": "Stwurz dashbord sprzedazy z przykladowymi danymi.",
    "normalized": "Stwórz dashboard sprzedaży z przykładowymi danymi.",
    "corrections": [
      {
        "from": "Stwurz",
        "to": "Stwórz"
      },
      {
        "from": "dashbord",
        "to": "dashboard"
      },
      {
        "from": "sprzedazy",
        "to": "sprzedaży"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.create",
          "args": {
            "kind": "dashboard",
            "name": "sprzedaz",
            "title": "Sprzedaż / dane demonstracyjne",
            "spec": {
              "rows": [
                {
                  "label": "Styczeń",
                  "value": 120
                },
                {
                  "label": "Luty",
                  "value": 180
                },
                {
                  "label": "Marzec",
                  "value": 150
                }
              ],
              "unit": "tys. zł",
              "source": "dane demonstracyjne"
            }
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "dashboardedit",
    "label": "Zmień dane",
    "text": "W dashboardzie sprzedaz ustaw Luty na 220.",
    "normalized": "W dashboardzie sprzedaz ustaw Luty na 220.",
    "corrections": [],
    "plan": {
      "steps": [
        {
          "op": "artifact.update",
          "args": {
            "ref": "artifact://sprzedaz",
            "spec": {
              "rows": [
                {
                  "label": "Styczeń",
                  "value": 120
                },
                {
                  "label": "Luty",
                  "value": 220
                },
                {
                  "label": "Marzec",
                  "value": 150
                }
              ],
              "unit": "tys. zł",
              "source": "dane demonstracyjne"
            }
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "app",
    "label": "Aplikacja",
    "text": "Zrob aplikacje lista-zadan z trzema krokami: opisz, sprawdz, zatwierdz.",
    "normalized": "Zrób aplikację lista-zadan z trzema krokami: opisz, sprawdź, zatwierdź.",
    "corrections": [
      {
        "from": "Zrob",
        "to": "Zrób"
      },
      {
        "from": "sprawdz",
        "to": "sprawdź"
      },
      {
        "from": "zatwierdz",
        "to": "zatwierdź"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.create",
          "args": {
            "kind": "app",
            "name": "lista-zadan",
            "title": "Moja lista zadań",
            "spec": {
              "items": [
                "Opisz",
                "Sprawdź",
                "Zatwierdź"
              ]
            }
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "deploy",
    "label": "Uruchom usługę",
    "text": "Uruchom aplikacje lista-zadan jako usluge lokalna na porcie 8801.",
    "normalized": "Uruchom aplikację lista-zadan jako usługę lokalną na porcie 8801.",
    "corrections": [
      {
        "from": "aplikacje",
        "to": "aplikację"
      },
      {
        "from": "usluge",
        "to": "usługę"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "service.deploy",
          "args": {
            "ref": "artifact://lista-zadan",
            "port": 8801
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "stop",
    "label": "Zatrzymaj usługę",
    "text": "Zatrzymaj usluge lista-zadan, nie usuwaj danych.",
    "normalized": "Zatrzymaj usługę lista-zadan, nie usuwaj danych.",
    "corrections": [
      {
        "from": "usluge",
        "to": "usługę"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "service.stop",
          "args": {
            "name": "lista-zadan"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "delete",
    "label": "Usuń odwracalnie",
    "text": "Usun dashboard sprzedaz z widoku, zachowaj historie.",
    "normalized": "Usuń dashboard sprzedaz z widoku, zachowaj historię.",
    "corrections": [
      {
        "from": "Usun",
        "to": "Usuń"
      },
      {
        "from": "historie",
        "to": "historię"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.delete",
          "args": {
            "ref": "artifact://sprzedaz"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "restore",
    "label": "Przywróć wersję",
    "text": "Przywroc sprzedaz do wersji 1.",
    "normalized": "Przywróć sprzedaz do wersji 1.",
    "corrections": [
      {
        "from": "Przywroc",
        "to": "Przywróć"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "artifact.restore",
          "args": {
            "ref": "artifact://sprzedaz",
            "version": 1
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "ci",
    "label": "GitHub CI",
    "text": "Dodaj CI github do projektu taskand, ale go nie uruchamiaj.",
    "normalized": "Dodaj CI github do projektu taskand, ale go nie uruchamiaj.",
    "corrections": [],
    "plan": {
      "steps": [
        {
          "op": "ci.prepare",
          "args": {
            "ref": "artifact://taskand",
            "provider": "github"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "pr",
    "label": "Propozycja zmiany",
    "text": "Wyslij zmiany taskand jako pull requst do {org}/taskand, bez merge.",
    "normalized": "Wyślij zmiany taskand jako pull request do {org}/taskand, bez merge.",
    "corrections": [
      {
        "from": "Wyslij",
        "to": "Wyślij"
      },
      {
        "from": "requst",
        "to": "request"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "github.pr",
          "args": {
            "ref": "artifact://taskand",
            "org": "{org}",
            "repo": "taskand",
            "base": "main",
            "title": "taskand: proposed update"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "gitlab-ci",
    "label": "GitLab CI",
    "text": "Dodaj pipeline GitLab do projektu taskand.",
    "normalized": "Dodaj pipeline GitLab do projektu taskand.",
    "corrections": [],
    "plan": {
      "steps": [
        {
          "op": "ci.prepare",
          "args": {
            "ref": "artifact://taskand",
            "provider": "gitlab"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "gitlab-project",
    "label": "GitLab · wymaga namespace",
    "text": "Stworz projekt taskand w GitLab.",
    "normalized": "Stwórz projekt taskand w GitLab.",
    "corrections": [
      {
        "from": "Stworz",
        "to": "Stwórz"
      }
    ],
    "plan": {
      "steps": [],
      "questions": [
        "Podaj zatwierdzony namespace_id GitLab. Czy użyć lokalnego artefaktu taskand?"
      ]
    }
  },
  {
    "id": "remote",
    "label": "Serwer · jawne ograniczenie",
    "text": "Wdrorz usluge taskand na produkcje na moim serwerze.",
    "normalized": "Wdróż usługę taskand na produkcję na moim serwerze.",
    "corrections": [
      {
        "from": "Wdrorz",
        "to": "Wdróż"
      },
      {
        "from": "usluge",
        "to": "usługę"
      }
    ],
    "plan": {
      "steps": [],
      "questions": [
        "Ta wersja nie ma zatwierdzonego adaptera zdalnego wdrożenia. Podaj środowisko docelowe; najpierw przygotuj osobny worker lub uruchom taskand na tym serwerze."
      ]
    }
  },
  {
    "id": "ambiguous",
    "label": "Nie zgaduj zaimka",
    "text": "Usun ja.",
    "normalized": "Usuń ją.",
    "corrections": [
      {
        "from": "Usun",
        "to": "Usuń"
      },
      {
        "from": "ja",
        "to": "ją"
      }
    ],
    "plan": {
      "steps": [],
      "questions": [
        "Który artefakt i którą wersję wskazuje „ją”?"
      ]
    }
  },
  {
    "id": "condition",
    "label": "Nie pomijaj warunku",
    "text": "Opublikuj taskand tylko jesli testy przeszly.",
    "normalized": "Opublikuj taskand tylko jeśli testy przeszły.",
    "corrections": [
      {
        "from": "jesli",
        "to": "jeśli"
      },
      {
        "from": "przeszly",
        "to": "przeszły"
      }
    ],
    "plan": {
      "steps": [],
      "questions": [
        "Wskaż konkretny pipeline i commit, których wynik mam zweryfikować; tej zależności nie zastąpię deklaracją."
      ]
    }
  },
  {
    "id": "inspect",
    "label": "Kontrola stanu",
    "text": "Sprawdz stan taskand.",
    "normalized": "Sprawdź stan taskand.",
    "corrections": [
      {
        "from": "Sprawdz",
        "to": "Sprawdź"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "taskand.inspect",
          "args": {}
        }
      ],
      "questions": []
    }
  },
  {
    "id": "next",
    "label": "Kandydat kontrolera",
    "text": "Przygotuj kolejna wersje kontrolera 0.5.1 z powitaniem „Budujemy razem”.",
    "normalized": "Przygotuj kolejną wersję kontrolera 0.5.1 z powitaniem „Budujemy razem”.",
    "corrections": [
      {
        "from": "kolejna",
        "to": "kolejną"
      },
      {
        "from": "wersje",
        "to": "wersję"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "orchestrator.propose",
          "args": {
            "version": "0.5.1",
            "welcome": "Budujemy razem"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "promote",
    "label": "Przekaż sterowanie",
    "text": "Przetestuj i aktywuj kontroler 0.5.1, cofnij przy bledzie.",
    "normalized": "Przetestuj i aktywuj kontroler 0.5.1, cofnij przy błędzie.",
    "corrections": [
      {
        "from": "bledzie",
        "to": "błędzie"
      }
    ],
    "plan": {
      "steps": [
        {
          "op": "orchestrator.promote",
          "args": {
            "version": "0.5.1"
          }
        }
      ],
      "questions": []
    }
  },
  {
    "id": "adapter",
    "label": "Dodaj dostawcę przez rozmowę",
    "text": "Dodaj nowy adapter LLM.",
    "normalized": "Dodaj nowy adapter LLM.",
    "corrections": [],
    "plan": {
      "steps": [],
      "questions": [
        "Podaj nazwę, base_url HTTPS, model i nazwę credential_ref. Sekret wprowadź przez credentials import, nie w zdaniu."
      ]
    }
  }
]
;
