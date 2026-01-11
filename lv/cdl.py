#!/usr/bin/env python3
"""
CircuitFlow - Современный визуальный редактор логических схем
Светлая тема с исправленными соединениями к точкам входа
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set


# Светлая цветовая палитра
BLOCK_THEMES: Dict[str, Dict[str, str]] = {
    "INPUT": {"fill": "#10b981", "outline": "#059669", "text": "#ffffff"},
    "OUTPUT": {"fill": "#3b82f6", "outline": "#2563eb", "text": "#ffffff"},
    "AND": {"fill": "#f59e0b", "outline": "#d97706", "text": "#ffffff"},
    "OR": {"fill": "#ef4444", "outline": "#dc2626", "text": "#ffffff"},
    "XOR": {"fill": "#8b5cf6", "outline": "#7c3aed", "text": "#ffffff"},
    "NOT": {"fill": "#06b6d4", "outline": "#0891b2", "text": "#ffffff"},
    "NAND": {"fill": "#f97316", "outline": "#ea580c", "text": "#ffffff"},
    "NOR": {"fill": "#ec4899", "outline": "#db2777", "text": "#ffffff"},
}


GATE_LOGIC: Dict[str, Dict[str, object]] = {
    "AND": {"inputs": 2, "func": lambda values: all(values)},
    "OR": {"inputs": 2, "func": lambda values: any(values)},
    "XOR": {"inputs": 2, "func": lambda values: sum(values) % 2 == 1},
    "NOT": {"inputs": 1, "func": lambda values: not values[0]},
    "NAND": {"inputs": 2, "func": lambda values: not all(values)},
    "NOR": {"inputs": 2, "func": lambda values: not any(values)},
    "OUTPUT": {"inputs": 1, "func": lambda values: values[0]},
}


@dataclass
class Wire:
    source: "CircuitNode"
    target: "CircuitNode"
    wire_id: int
    target_port: Optional[int] = None

    def update_position(self) -> None:
        x1, y1 = self.source.output_port()
        x2, y2 = self.target.input_port(self.target_port)
        self.source.app.workspace.coords(self.wire_id, x1, y1, x2, y2)


@dataclass
class CircuitNode:
    app: "CircuitFlow"
    node_type: str
    x: int = 60
    y: int = 60
    width: int = 100
    height: int = 60
    node_id: Optional[int] = None
    label_id: Optional[int] = None
    value: Optional[bool] = False
    is_active: bool = False
    input_wires: List[Wire] = field(default_factory=list)
    output_wires: List[Wire] = field(default_factory=list)
    port_ids: List[int] = field(default_factory=list)
    port_map: Dict[int, Wire] = field(default_factory=dict)
    indicator_id: Optional[int] = None

    def __post_init__(self) -> None:
        self.draw_node()

    def draw_node(self) -> None:
        canvas = self.app.workspace
        theme = BLOCK_THEMES.get(self.node_type, BLOCK_THEMES["AND"])
        
        # Рисуем прямоугольник
        self.node_id = canvas.create_rectangle(
            self.x, self.y, 
            self.x + self.width, self.y + self.height,
            fill=theme["fill"],
            outline=theme["outline"],
            width=2,
            tags="node"
        )
        
        self.label_id = canvas.create_text(
            self.x + self.width / 2,
            self.y + self.height / 2,
            text=self.get_display_text(),
            font=("Arial", 10, "bold"),
            fill=theme["text"],
            tags="node"
        )
        
        self.bind_interactions(self.node_id)
        self.bind_interactions(self.label_id)
        self.draw_ports()
        self.update_appearance()

    def get_display_text(self) -> str:
        if self.node_type == "INPUT":
            return "ВХОД\n●" if self.is_active else "ВХОД\n○"
        if self.node_type == "OUTPUT":
            return "ВЫХОД"
        return self.node_type

    def bind_interactions(self, item_id: int) -> None:
        canvas = self.app.workspace
        canvas.tag_bind(item_id, "<Button-1>", self.handle_click)
        canvas.tag_bind(item_id, "<B1-Motion>", self.handle_drag)
        canvas.tag_bind(item_id, "<ButtonRelease-1>", self.handle_release)
        canvas.tag_bind(item_id, "<Double-1>", self.handle_double_click)

    def handle_click(self, event: tk.Event) -> None:
        if self.app.current_mode == "wire":
            self.app.start_wire_connection(self)
            return
        self.app.select_node(self)
        self._drag_start = (event.x - self.x, event.y - self.y)

    def handle_drag(self, event: tk.Event) -> None:
        if getattr(self, "_drag_start", None) is None or self.app.current_mode == "wire":
            return
        dx, dy = self._drag_start
        self.move_node(event.x - dx, event.y - dy)

    def handle_release(self, _event: tk.Event) -> None:
        self._drag_start = None

    def handle_double_click(self, _event: tk.Event) -> None:
        if self.node_type == "INPUT":
            self.is_active = not self.is_active
            self.update_appearance()
            self.app.evaluate_circuit()

    def move_node(self, new_x: int, new_y: int) -> None:
        self.x = max(20, new_x)
        self.y = max(20, new_y)
        canvas = self.app.workspace
        
        canvas.coords(
            self.node_id,
            self.x, self.y, self.x + self.width, self.y + self.height
        )
        canvas.coords(
            self.label_id,
            self.x + self.width / 2,
            self.y + self.height / 2,
        )
        self.draw_ports()
        self.update_indicator()
        
        # Обновляем все связанные провода
        for wire in self.input_wires + self.output_wires:
            wire.update_position()

    def can_produce_output(self) -> bool:
        return self.node_type != "OUTPUT"

    def get_max_inputs(self) -> int:
        if self.node_type == "INPUT":
            return 0
        return int(GATE_LOGIC.get(self.node_type, {}).get("inputs", 2))

    def has_free_inputs(self) -> bool:
        return len(self.port_map) < self.get_max_inputs()

    def input_port(self, port_index: Optional[int] = None) -> tuple[int, int]:
        """Возвращает координаты конкретного входного порта"""
        positions = self.get_input_positions()
        if port_index is not None and 0 <= port_index < len(positions):
            port_y = positions[port_index]
        else:
            # Если порт не указан, используем первый свободный
            for i in range(len(positions)):
                if i not in self.port_map:
                    port_y = positions[i]
                    break
            else:
                port_y = positions[0] if positions else self.y + self.height / 2
        return (self.x, port_y)

    def output_port(self) -> tuple[int, int]:
        return (self.x + self.width, self.y + self.height / 2)

    def remove_wire(self, wire: Wire) -> None:
        if wire in self.input_wires:
            self.input_wires.remove(wire)
            self.free_input_port(wire)
        if wire in self.output_wires:
            self.output_wires.remove(wire)

    def update_label(self) -> None:
        if self.label_id is not None:
            self.app.workspace.itemconfigure(self.label_id, text=self.get_display_text())

    def draw_ports(self) -> None:
        canvas = self.app.workspace
        for pid in self.port_ids:
            canvas.delete(pid)
        self.port_ids.clear()

        port_color = "#2d3748"
        
        # Входные порты - рисуем точки для каждого входа
        input_positions = self.get_input_positions()
        for i, port_y in enumerate(input_positions):
            # Разные цвета для занятых и свободных портов
            fill_color = "#dc2626" if i in self.port_map else "#10b981"
            pid = canvas.create_oval(
                self.x - 4, port_y - 4,
                self.x, port_y + 4,
                fill=fill_color, outline="", tags="port"
            )
            self.port_ids.append(pid)

        # Выходной порт
        if self.can_produce_output():
            port_y = self.y + self.height / 2
            pid = canvas.create_oval(
                self.x + self.width, port_y - 4,
                self.x + self.width + 4, port_y + 4,
                fill="#3b82f6", outline="", tags="port"
            )
            self.port_ids.append(pid)

    def get_input_positions(self) -> List[float]:
        """Возвращает позиции Y для всех входных портов"""
        input_count = self.get_max_inputs()
        if input_count <= 0:
            return []
        return [
            self.y + self.height * (idx + 1) / (input_count + 1)
            for idx in range(input_count)
        ]

    def assign_input_port(self, wire: Wire) -> Optional[int]:
        """Назначает свободный порт для соединения"""
        input_count = self.get_max_inputs()
        if input_count <= 0:
            return None
        
        # Ищем первый свободный порт
        for idx in range(input_count):
            if idx not in self.port_map:
                self.port_map[idx] = wire
                # Перерисовываем порты чтобы показать занятый
                self.draw_ports()
                return idx
        return None

    def free_input_port(self, wire: Wire) -> None:
        """Освобождает порт при удалении соединения"""
        for idx, w in list(self.port_map.items()):
            if w == wire:
                del self.port_map[idx]
                # Перерисовываем порты чтобы показать свободный
                self.draw_ports()
                break

    def update_appearance(self) -> None:
        if self.node_id is None:
            return
            
        theme = BLOCK_THEMES.get(self.node_type, BLOCK_THEMES["AND"])
        if self.node_type == "INPUT":
            theme = BLOCK_THEMES["INPUT"] if self.is_active else {
                "fill": "#9ca3af", "outline": "#6b7280", "text": "#ffffff"
            }
            
        self.app.workspace.itemconfigure(self.node_id, fill=theme["fill"], outline=theme["outline"])
        self.app.workspace.itemconfigure(self.label_id, fill=theme["text"])
        self.update_label()
        self.update_indicator()

    def update_indicator(self) -> None:
        canvas = self.app.workspace
        if self.node_type != "OUTPUT":
            if hasattr(self, 'indicator_id') and self.indicator_id:
                canvas.delete(self.indicator_id)
                self.indicator_id = None
            return
        
        radius = 6
        cx = self.x + self.width - 15
        cy = self.y + self.height - 15
        
        if self.indicator_id is None:
            self.indicator_id = canvas.create_oval(
                cx - radius, cy - radius,
                cx + radius, cy + radius,
                outline="", width=0, tags="indicator"
            )
        else:
            canvas.coords(
                self.indicator_id,
                cx - radius, cy - radius,
                cx + radius, cy + radius,
            )
        
        if self.value is None:
            color = "#9ca3af"
        elif bool(self.value):
            color = "#10b981"
        else:
            color = "#ef4444"
        canvas.itemconfigure(self.indicator_id, fill=color)


class CircuitFlow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("CircuitFlow - Редактор логических схем")
        self.root.geometry("1200x700")
        self.root.configure(bg="white")
        
        self.current_mode = "select"
        self.nodes: List[CircuitNode] = []
        self.wires: List[Wire] = []
        self.selected_node: Optional[CircuitNode] = None
        self.wire_start: Optional[CircuitNode] = None
        
        self.node_spacing = 80
        self.initial_positions = {
            "INPUT": (80, 80),
            "LOGIC": (80, 200),
            "OUTPUT": (80, 320),
        }
        self.node_counters = {
            "INPUT": 0,
            "LOGIC": 0,
            "OUTPUT": 0,
        }
        
        self.setup_interface()

    def setup_interface(self) -> None:
        # Главный контейнер
        main_container = ttk.Frame(self.root, padding=10)
        main_container.pack(fill=tk.BOTH, expand=True)

        # Левая панель инструментов
        tool_panel = ttk.Frame(main_container, width=180)
        tool_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        # Заголовок
        title_label = ttk.Label(
            tool_panel,
            text="CircuitFlow",
            font=("Arial", 14, "bold"),
            foreground="#3b82f6"
        )
        title_label.pack(pady=(0, 15))

        # Раздел элементов схемы
        elements_frame = ttk.LabelFrame(tool_panel, text="Элементы схемы", padding=8)
        elements_frame.pack(fill=tk.X, pady=(0, 10))

        element_buttons = [
            ("Вход", "INPUT"),
            ("AND", "AND"),
            ("OR", "OR"),
            ("XOR", "XOR"),
            ("NOT", "NOT"),
            ("NAND", "NAND"),
            ("NOR", "NOR"),
            ("Выход", "OUTPUT"),
        ]

        for text, node_type in element_buttons:
            btn = ttk.Button(
                elements_frame,
                text=text,
                command=lambda nt=node_type: self.add_node(nt),
                width=15
            )
            btn.pack(fill=tk.X, pady=2)

        # Раздел инструментов
        tools_frame = ttk.LabelFrame(tool_panel, text="Инструменты", padding=8)
        tools_frame.pack(fill=tk.X, pady=(0, 10))

        self.wire_btn = ttk.Button(
            tools_frame,
            text="Соединить",
            command=self.toggle_wire_mode,
            width=15
        )
        self.wire_btn.pack(fill=tk.X, pady=2)

        ttk.Button(
            tools_frame,
            text="Удалить",
            command=self.remove_selected,
            width=15
        ).pack(fill=tk.X, pady=2)

        ttk.Button(
            tools_frame,
            text="Сброс",
            command=self.clear_workspace,
            width=15
        ).pack(fill=tk.X, pady=2)

        # Статус
        status_frame = ttk.LabelFrame(tool_panel, text="Статус", padding=8)
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.status_text = tk.StringVar(value="Добавьте элементы на схему")
        status_label = ttk.Label(
            status_frame,
            textvariable=self.status_text,
            wraplength=160,
            justify=tk.CENTER,
            background="#f3f4f6",
            relief="solid",
            borderwidth=1
        )
        status_label.pack(fill=tk.X, pady=2)

        # Правая область - рабочее пространство и таблица истинности
        right_panel = ttk.Frame(main_container)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Рабочее пространство
        workspace_frame = ttk.LabelFrame(right_panel, text="Рабочая область", padding=5)
        workspace_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.workspace = tk.Canvas(
            workspace_frame,
            bg="#f8fafc",
            highlightthickness=1,
            highlightbackground="#d1d5db",
            relief='solid'
        )
        self.workspace.pack(fill=tk.BOTH, expand=True)

        # Таблица истинности
        truth_frame = ttk.LabelFrame(right_panel, text="Таблица истинности", padding=5)
        truth_frame.pack(fill=tk.BOTH, pady=(8, 0))

        # Создаем фрейм для таблицы с прокруткой
        table_container = ttk.Frame(truth_frame)
        table_container.pack(fill=tk.BOTH, expand=True)

        self.truth_table = ttk.Treeview(
            table_container,
            show="headings",
            height=6
        )

        scrollbar = ttk.Scrollbar(
            table_container,
            orient=tk.VERTICAL,
            command=self.truth_table.yview
        )
        self.truth_table.configure(yscrollcommand=scrollbar.set)
        
        self.truth_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.update_truth_display()

    def get_node_category(self, node_type: str) -> str:
        if node_type == "INPUT":
            return "INPUT"
        if node_type == "OUTPUT":
            return "OUTPUT"
        return "LOGIC"

    def get_next_position(self, node_type: str) -> tuple[int, int]:
        category = self.get_node_category(node_type)
        base_x, base_y = self.initial_positions[category]
        offset = self.node_counters[category] * self.node_spacing
        self.node_counters[category] += 1
        return base_x, base_y + offset

    def add_node(self, node_type: str) -> None:
        x, y = self.get_next_position(node_type)
        node = CircuitNode(self, node_type, x=x, y=y)
        self.nodes.append(node)
        self.status_text.set(f"Добавлен {node_type}")
        self.update_truth_display()

    def select_node(self, node: CircuitNode) -> None:
        if self.selected_node == node:
            return
        if self.selected_node:
            self.workspace.itemconfigure(self.selected_node.node_id, width=2)
        self.selected_node = node
        self.workspace.itemconfigure(node.node_id, width=3)

    def toggle_wire_mode(self) -> None:
        if self.current_mode == "wire":
            self.current_mode = "select"
            self.wire_start = None
            self.wire_btn.configure(text="Соединить")
            self.status_text.set("Режим выбора")
        else:
            self.current_mode = "wire"
            self.wire_start = None
            self.wire_btn.configure(text="Отмена")
            self.status_text.set("Выберите источник соединения")

    def start_wire_connection(self, node: CircuitNode) -> None:
        if self.wire_start is None:
            # Выбираем источник (должен иметь выход)
            if node.can_produce_output():
                self.wire_start = node
                self.status_text.set(f"Источник выбран. Выберите входной порт приемника")
            else:
                messagebox.showinfo("Ошибка", "Этот элемент не может быть источником")
            return
        
        # Выбираем приемник (должен иметь свободные входы)
        if node == self.wire_start:
            self.status_text.set("Нельзя соединить элемент сам с собой")
            return

        if not node.has_free_inputs():
            messagebox.showinfo("Ошибка", "У элемента нет свободных входов")
            return

        # Создаем соединение
        wire = Wire(
            source=self.wire_start,
            target=node,
            wire_id=self.workspace.create_line(
                *self.wire_start.output_port(),
                *node.input_port(),  # Будет подключен к конкретному порту
                width=2,
                fill="#4b5563",
                arrow=tk.LAST,
                arrowshape=(6, 8, 3),
                tags="wire"
            ),
        )
        
        # Назначаем конкретный порт
        port = node.assign_input_port(wire)
        if port is None:
            self.workspace.delete(wire.wire_id)
            messagebox.showinfo("Ошибка", "Нет свободных портов")
            self.wire_start = None
            self.current_mode = "select"
            self.status_text.set("Нет свободных входов")
            return
            
        wire.target_port = port
        self.wires.append(wire)
        self.wire_start.output_wires.append(wire)
        node.input_wires.append(wire)
        
        # Обновляем позицию провода чтобы он вел к правильному порту
        wire.update_position()
        
        self.status_text.set(f"Соединение установлено (порт {port + 1})")
        self.update_truth_display()
        self.toggle_wire_mode()

    def remove_node(self, node: CircuitNode) -> None:
        # Удаляем все связанные соединения
        for wire in list(node.input_wires):
            self.delete_wire(wire, silent=True)
        for wire in list(node.output_wires):
            self.delete_wire(wire, silent=True)
            
        # Удаляем графические элементы
        if node.node_id:
            self.workspace.delete(node.node_id)
        if node.label_id:
            self.workspace.delete(node.label_id)
        for pid in node.port_ids:
            self.workspace.delete(pid)
        if hasattr(node, 'indicator_id') and node.indicator_id:
            self.workspace.delete(node.indicator_id)
            
        self.nodes.remove(node)
        self.update_truth_display()

    def delete_wire(self, wire: Wire, silent: bool = False) -> None:
        wire.source.remove_wire(wire)
        wire.target.remove_wire(wire)
        self.workspace.delete(wire.wire_id)
        if wire in self.wires:
            self.wires.remove(wire)
        if not silent:
            self.update_truth_display()

    def remove_selected(self) -> None:
        if not self.selected_node:
            self.status_text.set("Ничего не выбрано")
            return
        self.remove_node(self.selected_node)
        self.selected_node = None
        self.status_text.set("Элемент удален")

    def clear_workspace(self) -> None:
        for node in list(self.nodes):
            self.remove_node(node)
        self.wires.clear()
        self.selected_node = None
        self.wire_start = None
        self.current_mode = "select"
        for key in self.node_counters:
            self.node_counters[key] = 0
        self.update_truth_display()
        self.status_text.set("Рабочая область очищена")

    def compute_circuit(self, input_override: Optional[Dict[int, bool]] = None) -> Dict[int, Optional[bool]]:
        """Внутренний метод для вычисления схемы"""
        override = input_override or {}
        results: Dict[int, Optional[bool]] = {}

        def compute_node(node: CircuitNode, call_stack: Set[int]) -> Optional[bool]:
            node_id = id(node)
            if node_id in results:
                return results[node_id]
            if node_id in call_stack:
                raise ValueError("Обнаружена циклическая зависимость")
                
            if node.node_type == "INPUT":
                if not node.is_active:
                    results[node_id] = None
                    return None
                result = override.get(node_id, bool(node.value))
                results[node_id] = result
                return result
                
            call_stack.add(node_id)
            input_values: List[bool] = []
            
            for wire in node.input_wires:
                source_value = compute_node(wire.source, call_stack)
                if source_value is None:
                    call_stack.remove(node_id)
                    results[node_id] = None
                    return None
                input_values.append(source_value)
                
            required_inputs = node.get_max_inputs()
            if len(input_values) < required_inputs:
                results[node_id] = None
                call_stack.remove(node_id)
                return None
                
            logic_func: Optional[Callable[[List[bool]], bool]] = GATE_LOGIC.get(node.node_type, {}).get("func")
            if logic_func is None:
                results[node_id] = None
            else:
                results[node_id] = bool(logic_func(input_values))
                
            call_stack.remove(node_id)
            return results[node_id]

        for node in self.nodes:
            compute_node(node, set())
        return results

    def evaluate_circuit(self) -> None:
        """Публичный метод для вычисления и обновления схемы"""
        try:
            results = self.compute_circuit()
            for node in self.nodes:
                node.value = results.get(id(node))
                node.update_label()
                node.update_indicator()
            self.status_text.set("Расчет завершен")
            self.update_truth_display()
        except ValueError as e:
            messagebox.showerror("Ошибка схемы", str(e))
            self.status_text.set("Ошибка: проверьте соединения")

    def update_truth_display(self) -> None:
        input_nodes = [node for node in self.nodes if node.node_type == "INPUT"]
        output_nodes = [node for node in self.nodes if node.node_type == "OUTPUT"]

        active_inputs = [node for node in input_nodes if node.is_active]

        # Очищаем таблицу
        for item in self.truth_table.get_children():
            self.truth_table.delete(item)

        if not input_nodes or not output_nodes:
            self.truth_table.configure(columns=("INFO",))
            self.truth_table.heading("INFO", text="Информация")
            message = "Добавьте INPUT и OUTPUT элементы" if not input_nodes or not output_nodes else "Активируйте входные элементы"
            self.truth_table.insert("", tk.END, values=(message,))
            return

        if not active_inputs:
            self.truth_table.configure(columns=("INFO",))
            self.truth_table.heading("INFO", text="Информация")
            self.truth_table.insert("", tk.END, values=("Активируйте входные элементы (двойной клик по INPUT)",))
            return

        if len(input_nodes) > 8:
            self.truth_table.configure(columns=("INFO",))
            self.truth_table.heading("INFO", text="Информация")
            self.truth_table.insert("", tk.END, values=("Слишком много входов для отображения",))
            return

        # Генерируем таблицу истинности
        table_rows: List[List[str]] = []
        total_combinations = 1 << len(active_inputs)

        try:
            for combination in range(total_combinations):
                override = {
                    id(active_inputs[i]): bool((combination >> i) & 1)
                    for i in range(len(active_inputs))
                }
                results = self.compute_circuit(override)
                row = [str(int(override[id(node)])) for node in active_inputs]
                for node in output_nodes:
                    value = results.get(id(node))
                    row.append("-" if value is None else str(int(bool(value))))
                table_rows.append(row)
        except ValueError as e:
            messagebox.showerror("Ошибка схемы", str(e))
            return

        # Настраиваем колонки таблицы
        columns = [f"IN{i+1}" for i in range(len(active_inputs))] + [f"OUT{j+1}" for j in range(len(output_nodes))]
        self.truth_table.configure(columns=columns)
        for col in columns:
            self.truth_table.heading(col, text=col)
            self.truth_table.column(col, width=60, anchor=tk.CENTER)

        # Заполняем таблицу
        for row in table_rows:
            self.truth_table.insert("", tk.END, values=row)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    # Настраиваем светлую тему
    style = ttk.Style()
    style.theme_use('clam')
    
    app = CircuitFlow()
    app.run()