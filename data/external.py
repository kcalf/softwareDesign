from domain.model import add

class MockNotificationGateway:
    def send(self, state, recipient, message, path):
        if recipient:
            add(state["notifications"], recipient=recipient, message=message, path=path, read=False)
