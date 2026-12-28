from controllers import (
    auth_controller,
    borrows_controller,
    events_controller,
    home_controller,
    inventory_controller,
)

##jotogula folder ache shob ekhane initialize kortese, app.py er shathe connect hocche


def register_controllers(app):
    auth_controller.register_routes(app)
    home_controller.register_routes(app)
    events_controller.register_routes(app)
    inventory_controller.register_routes(app)
    borrows_controller.register_routes(app)
##controller diye front end and back end er communication hoy