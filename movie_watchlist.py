from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
import json
from pathlib import Path
from typing import Any

import flet as ft


class WatchStatus(Enum):
    PLANNED = "в планах"
    WATCHING = "смотрю"
    FINISHED = "просмотрено"


class MovieError(Exception):
    pass


class MovieValidationError(MovieError):
    pass


class ItemNotFoundError(MovieError):
    pass


class WatchItem(ABC):
    item_type = "base"

    def __init__(self, item_id: int, title: str, genre: str, rating: int = 0, status: WatchStatus = WatchStatus.PLANNED):
        self.id = item_id
        self._title = ""
        self.title = title
        self.genre = genre.strip() or "без жанра"
        self.rating = int(rating)
        self.status = status

        if self.rating < 0 or self.rating > 10:
            raise MovieValidationError("Рейтинг должен быть от 0 до 10")

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        if not value or not value.strip():
            raise MovieValidationError("Название пустое")
        self._title = value.strip()

    def start(self) -> None:
        self.status = WatchStatus.WATCHING

    def finish(self) -> None:
        self.status = WatchStatus.FINISHED

    @abstractmethod
    def total_time(self) -> int:
        pass

    @abstractmethod
    def short_info(self) -> str:
        pass

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.item_type,
            "id": self.id,
            "title": self.title,
            "genre": self.genre,
            "rating": self.rating,
            "status": self.status.name,
        }


class Movie(WatchItem):
    item_type = "movie"

    def __init__(self, item_id: int, title: str, genre: str, minutes: int, rating: int = 0, status: WatchStatus = WatchStatus.PLANNED):
        super().__init__(item_id, title, genre, rating, status)
        self.minutes = int(minutes)

    def total_time(self) -> int:
        return self.minutes

    def short_info(self) -> str:
        return f"Фильм: {self.title}, {self.genre}, {self.minutes} мин | оценка {self.rating}/10 | {self.status.value}"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["minutes"] = self.minutes
        return data


class Series(WatchItem):
    item_type = "series"

    def __init__(self, item_id: int, title: str, genre: str, episodes: int, episode_minutes: int, rating: int = 0, status: WatchStatus = WatchStatus.PLANNED):
        super().__init__(item_id, title, genre, rating, status)
        self.episodes = int(episodes)
        self.episode_minutes = int(episode_minutes)

    def total_time(self) -> int:
        return self.episodes * self.episode_minutes

    def short_info(self) -> str:
        return f"Сериал: {self.title}, {self.genre}, {self.episodes} серий | {self.total_time()} мин | оценка {self.rating}/10 | {self.status.value}"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["episodes"] = self.episodes
        data["episode_minutes"] = self.episode_minutes
        return data


class WatchFactory:
    @staticmethod
    def from_dict(data: dict[str, Any]) -> WatchItem:
        status = WatchStatus[data["status"]]

        if data["type"] == "movie":
            return Movie(data["id"], data["title"], data["genre"], data["minutes"], data["rating"], status)

        if data["type"] == "series":
            return Series(data["id"], data["title"], data["genre"], data["episodes"], data["episode_minutes"], data["rating"], status)

        raise MovieValidationError("Неизвестный тип")


class WatchStorage:
    def __init__(self, filename: str = "movie_watchlist.json"):
        self.path = Path(filename)

    def load(self) -> list[WatchItem]:
        if not self.path.exists():
            return []

        with self.path.open("r", encoding="utf-8") as file:
            raw = json.load(file)

        return [WatchFactory.from_dict(item) for item in raw]

    def save(self, items: list[WatchItem]) -> None:
        with self.path.open("w", encoding="utf-8") as file:
            json.dump([item.to_dict() for item in items], file, ensure_ascii=False, indent=4)


class WatchService:
    def __init__(self, storage: WatchStorage):
        self.storage = storage
        self.items = storage.load()

    def _next_id(self) -> int:
        return 1 if not self.items else max(item.id for item in self.items) + 1

    def add_movie(self, title: str, genre: str, minutes: int, rating: int) -> None:
        self.items.append(Movie(self._next_id(), title, genre, minutes, rating))
        self.storage.save(self.items)

    def add_series(self, title: str, genre: str, episodes: int, episode_minutes: int, rating: int) -> None:
        self.items.append(Series(self._next_id(), title, genre, episodes, episode_minutes, rating))
        self.storage.save(self.items)

    def find(self, item_id: int) -> WatchItem:
        for item in self.items:
            if item.id == item_id:
                return item
        raise ItemNotFoundError("Запись не найдена")

    def start(self, item_id: int) -> None:
        self.find(item_id).start()
        self.storage.save(self.items)

    def finish(self, item_id: int) -> None:
        self.find(item_id).finish()
        self.storage.save(self.items)

    def delete(self, item_id: int) -> None:
        item = self.find(item_id)
        self.items.remove(item)
        self.storage.save(self.items)

    def total_minutes(self) -> int:
        return sum(item.total_time() for item in self.items)


class MovieApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.service = WatchService(WatchStorage())

        self.item_type = ft.Dropdown(
            label="Тип",
            value="Фильм",
            options=[ft.dropdown.Option("Фильм"), ft.dropdown.Option("Сериал")],
            width=150,
            on_change=self.type_changed,
        )
        self.title = ft.TextField(label="Название", width=220)
        self.genre = ft.TextField(label="Жанр", width=150)
        self.number1 = ft.TextField(label="Минуты", width=130)
        self.number2 = ft.TextField(label="Мин/серия", width=130, disabled=True)
        self.rating = ft.TextField(label="Оценка 0-10", width=130)
        self.message = ft.Text("")
        self.total = ft.Text("")
        self.items = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

    def build(self):
        self.page.title = "Movie Watchlist"
        self.page.window_width = 810
        self.page.window_height = 670

        self.page.add(
            ft.Column([
                ft.Text("Movie Watchlist", size=26, weight=ft.FontWeight.BOLD),
                ft.Text("Список фильмов и сериалов, чтоб не забыть посмотреть"),
                ft.Row([self.item_type, self.title, self.genre, self.number1, self.number2, self.rating], wrap=True),
                ft.Row([
                    ft.ElevatedButton("Добавить", on_click=self.add),
                    ft.OutlinedButton("Обновить", on_click=lambda e: self.refresh()),
                ]),
                self.message,
                self.total,
                ft.Divider(),
                self.items,
            ], expand=True)
        )
        self.refresh()

    def type_changed(self, e):
        if self.item_type.value == "Фильм":
            self.number1.label = "Минуты"
            self.number2.disabled = True
            self.number2.value = ""
        else:
            self.number1.label = "Серии"
            self.number2.label = "Мин/серия"
            self.number2.disabled = False
        self.page.update()

    def add(self, e):
        try:
            rating = int(self.rating.value or 0)

            if self.item_type.value == "Фильм":
                self.service.add_movie(self.title.value, self.genre.value, int(self.number1.value), rating)
            else:
                self.service.add_series(self.title.value, self.genre.value, int(self.number1.value), int(self.number2.value), rating)

            self.title.value = ""
            self.genre.value = ""
            self.number1.value = ""
            self.number2.value = ""
            self.rating.value = ""
            self.message.value = "Добавлено"
            self.refresh()
        except Exception as error:
            self.message.value = f"Ошибка: {error}"
            self.page.update()

    def refresh(self):
        self.items.controls.clear()
        self.total.value = f"Всего времени в списке: {self.service.total_minutes()} минут"

        if not self.service.items:
            self.items.controls.append(ft.Text("Список пока пустой"))
        else:
            for item in self.service.items:
                self.items.controls.append(self.card(item))

        self.page.update()

    def card(self, item: WatchItem):
        return ft.Container(
            padding=10,
            margin=ft.margin.only(bottom=8),
            border_radius=10,
            bgcolor=ft.Colors.PURPLE_50,
            content=ft.Column([
                ft.Text(f"#{item.id} {item.short_info()}"),
                ft.Row([
                    ft.TextButton("Смотрю", on_click=lambda e, i=item.id: self.do_start(i)),
                    ft.TextButton("Просмотрено", on_click=lambda e, i=item.id: self.do_finish(i)),
                    ft.TextButton("Удалить", on_click=lambda e, i=item.id: self.do_delete(i)),
                ])
            ])
        )

    def do_start(self, item_id: int):
        self.service.start(item_id)
        self.refresh()

    def do_finish(self, item_id: int):
        self.service.finish(item_id)
        self.refresh()

    def do_delete(self, item_id: int):
        self.service.delete(item_id)
        self.refresh()


def main(page: ft.Page):
    MovieApp(page).build()


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main)
    else:
        ft.app(target=main)
