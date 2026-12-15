(function(window) {
  "use strict";

  window.GOVUK.NotifyModules.RegisterSecurityKey = function() {
    this.start = function(component) {
      $(component)
        .on('click', function(event) {
          event.preventDefault();

          // hide any existing error prompt
          window.GOVUK.ErrorBanner.hideBanner();

          fetch('/webauthn/register')
            .then((response) => {
              if (!response.ok) {
                throw Error(response.statusText);
              }

              return response.arrayBuffer();
            })
            .then((data) => {
              var options = window.CBOR.decode(data);
              // triggers browser dialogue to select authenticator
              return window.navigator.credentials.create(options);
            })
            .then((credential) => {
              return postWebAuthnCreateResponse(
                credential, component.data('csrfToken')
              );
            })
            .then((response) => {
              if (!response.ok) {
                throw Error(response.statusText);
              }

              window.location.href = "/user-profile/security-keys/create/authenticate";
            })
            .catch((error) => {
              console.error(error);
              // some browsers will show an error dialogue for some
              // errors; to be safe we always display an error message on the page.
              window.GOVUK.ErrorBanner.showBanner();
            });
        });
    };
  };

  function postWebAuthnCreateResponse(credential, csrf_token) {
    const response = credential.response;
    return fetch('/webauthn/register', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrf_token },
      body: window.CBOR.encode({
        rawId: new Uint8Array(credential.rawId),
        attestationObject: new Uint8Array(response.attestationObject),
        clientDataJSON: new Uint8Array(response.clientDataJSON),
      })
    });
  }
})(window);
