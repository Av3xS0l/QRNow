import os
import qrcode
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import Header, Footer, Input, Button, Label, RadioSet, RadioButton, Static
from textual.reactive import reactive
from textual.binding import Binding
import io
from PIL import Image, ImageDraw

class QRPreview(Static):
    """Widget to display the QR code as ASCII/Block art."""
    
    def update_qr(self, qr_object):
        if not qr_object:
            self.update("")
            return
            
        # render_qr returns a string representation suitable for terminals
        f = io.StringIO()
        qr_object.print_ascii(out=f, invert=True)
        f.seek(0)
        self.update(f.read())

FILE_TYPES = ['png', 'svg', 'jpg']


def parseRGB(colour: str) -> str:
    vals = colour.strip("()").split(",")
    cols = []
    for t in vals:
        if int(t) < 0: cols.append(0)
        elif int(t) > 255: cols.append(255)
        else: cols.append(int(t))
    
    while len(cols) < 4:
        cols.append(255)

    return f"#{cols[0]:02X}{cols[1]:02X}{cols[2]:02X}{cols[3]:02X}"

def parseHEX(colour: str) -> tuple:
    cc = colour.strip().strip("#")

    if len(cc) in (3, 4):
        cc = "".join([c*2 for c in cc])

    if len(cc) == 6:
        cc += "FF"
        
    cRGB = [int(cc[i:i+2], 16) for i in (0, 2, 4, 6)]
    return tuple(cRGB)

class QRGenApp(App):
    CSS = f"""
    Screen {{
        layout: horizontal;
    }}

    #sidebar {{
        width: 80;
        height: 100%;
        dock: left;
        padding: 1 2;
    }}

    #file_format{{
        layout: horizontal;
    }}

   
    #preview-area {{
        width: 1fr;
        height: 100%;
        align: center middle;
        content-align: center middle;
    }}

    #preview-widget {{
        width: auto;
        height: auto;
        border: none;
    }}

    .label {{
        margin-top: 1;
        color: $text-disabled;
    }}
    
    Input {{
        margin-bottom: 1;
    }}

    .color-container {{
        height: auto;
        layout: horizontal;
        margin-bottom: 1;
    }}
    
    .color-container Input {{
        margin-bottom: 0;
        width: 1fr;
    }}
    
    .color-preview {{
        width: 4;
        height: 3;
        margin-left: 1;

        background: $surface;
    }}

    Button {{
        width: {int(100/len(FILE_TYPES))}%;
        margin-top: 2;
        margin-left: 2;
        margin-right: 2;
    }}

    #btn-save {{
        width: 40%;
        margin-left: 0;
        margin-right: 0;
        margin-top: 4;
    }}
    
    #status-bar {{
        dock: bottom;
        height: 1; 
        background: $primary-darken-2;
        color: $text;
    }}
    """

    # Reactive variables to track state
    qr_data = reactive("Piemēra teksts")
    file_format = reactive("png")
    
    def compose(self) -> ComposeResult:
        
        # Left Sidebar: Controls
        with Container(id="sidebar"):
            yield Label("QR Content:", classes="label")
            yield Input(placeholder="Text or URL", id="input-content", value=self.qr_data)
            
            yield Label("Output Directory:", classes="label")
            yield Input(placeholder="/path/to/save", id="input-path", value=os.getcwd())

            yield Label("Fill Color (Hex | RGB):", classes="label")
            with Horizontal(classes="color-container"):
                yield Input(placeholder="(0,0,0,255)", id="input-fill", value="(0,0,0,255)")
                yield Static(id="preview-fill", classes="color-preview")
            
            yield Label("Back Color (Hex | RGB):", classes="label")
            with Horizontal(classes="color-container"):
                yield Input(placeholder="(255,255,255,255)", id="input-back", value="(255,255,255,0)")
                yield Static(id="preview-back", classes="color-preview")

            yield Label("Format:", classes="label")
            with Container(id="file_format"):
                for t in FILE_TYPES:
                    yield Button(t.upper(), id=f"fmt-{t}")
            
            
            yield Button("Save", variant="primary", id="btn-save")

        # Right Area: Preview
        with Container(id="preview-area"):
            yield QRPreview(id="preview-widget")
            
        yield Label("", id="status-bar")
        yield Footer()

        

    def on_mount(self) -> None:
        self.generate_preview()
        self.query_one("#fmt-png", Button).disabled = True
        self.update_color_preview("input-fill", "preview-fill")
        self.update_color_preview("input-back", "preview-back")

    def update_color_preview(self, input_id, preview_id):
        val = self.query_one(f"#{input_id}", Input).value
        color = val
        if "," in val:
            try:
                color = parseRGB(val)
            except:
                return # Keep previous valid color if parsing fails
        
        if not color: return

        try:
            self.query_one(f"#{preview_id}", Static).styles.background = color
        except:
            pass # Invalid color string for Styles

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "input-content":
            self.qr_data = event.value
            self.generate_preview()
        elif event.input.id == "input-fill":
            self.update_color_preview("input-fill", "preview-fill")
        elif event.input.id == "input-back":
            self.update_color_preview("input-back", "preview-back")


    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save":
            self.save_qr()
            return
        for t in FILE_TYPES:
            self.query_one(f"#fmt-{t}", Button).disabled = False
            if event.button.id == f"fmt-{t}":
                self.file_format = t
                self.query_one(f"#fmt-{t}", Button).disabled = True

    def get_qr_object(self):
        qr = qrcode.QRCode(version=1, box_size=1, border=2)
        qr.add_data(self.qr_data)
        qr.make(fit=True)
        return qr

    def generate_preview(self):
        """Updates the ASCII preview widget."""
        if not self.qr_data:
            self.query_one("#preview-widget", QRPreview).update("Start typing...")
            return
            
        try:
            qr = self.get_qr_object()
            self.query_one("#preview-widget", QRPreview).update_qr(qr)
        except Exception as e:
            self.query_one("#preview-widget", QRPreview).update(f"Preview Error: {e}")


    def save_qr(self):
        """Generates the actual image file and saves it."""
        content = self.query_one("#input-content", Input).value
        fill_color = self.query_one("#input-fill", Input).value or "(0,0,0,255)"
        back_color = self.query_one("#input-back", Input).value or "(255,255,255,255)"
        output_dir = self.query_one("#input-path", Input).value
        

        if fill_color.strip().startswith("(") or "," in fill_color:
            fill_color = parseRGB(fill_color)
        
        if back_color.strip().startswith("(") or "," in back_color:
            back_color = parseRGB(back_color)
        

        fill_color_t = parseHEX(fill_color)
        back_color_t = parseHEX(back_color)

        if not content:
            self.notify("Error: No content to encode.", severity="error")
            return

        try:
            BOX_SIZE = 10
            qr = qrcode.QRCode(version=1, box_size=BOX_SIZE, border=4)
            qr.add_data(content)
            qr.make(fit=True)

            # Construct Path
            filename = f"qr_code.{self.file_format}"
            full_path = os.path.join(output_dir, filename)

            # Generate and Save Image
            if self.file_format == "svg":
                img = qr.make_image(image_factory=qrcode.image.svg.SvgImage) # type: ignore
                img.save(full_path) # type: ignore
            else:

                matrix = qr.get_matrix()
                mod_count = len(matrix)
                img_size = mod_count * BOX_SIZE
                
                # Create RGBA image
                img = Image.new("RGBA", (img_size, img_size), back_color_t) 
                draw = ImageDraw.Draw(img)

                for r in range(mod_count):
                    for c in range(mod_count):
                        if matrix[r][c]: # If module is black/filled
                            x = c * BOX_SIZE
                            y = r * BOX_SIZE
                            # Draw rectangle for the module
                            draw.rectangle([(x, y), (x + BOX_SIZE, y + BOX_SIZE)], fill=fill_color_t)

                if self.file_format == "jpg":
                    img = img.convert("RGB")

                img.save(full_path)
            
            self.notify(f"Saved to {full_path}", severity="information")
            self.query_one("#status-bar", Label).update(f"Last saved: {full_path}")

        except Exception as e:
            self.notify(f"Save Failed: {str(e)}", severity="error")
            self.query_one("#status-bar", Label).update(f"Error: {str(e)}")

if __name__ == "__main__":
    app = QRGenApp()
    app.run()