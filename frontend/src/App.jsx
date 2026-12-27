
import { useEffect, useMemo, useState } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const categories = [
  { name: 'All', emoji: '🍽️' },
  { name: 'South Indian', emoji: '🥘' },
  { name: 'North Indian', emoji: '🍛' },
  { name: 'Chinese', emoji: '🥡' },
  { name: 'Italian', emoji: '🍕' },
  { name: 'Biryani', emoji: '🍚' },
  { name: 'Desserts', emoji: '🍰' },
]

async function getError(response) {
  try {
    const data = await response.json()
    return data.detail || data.message || 'Something went wrong.'
  } catch {
    return 'Something went wrong. Please try again.'
  }
}

function App() {
  const [restaurants, setRestaurants] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [city, setCity] = useState('Chennai')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')

  const [token, setToken] = useState(
    () => localStorage.getItem('twiggy_token') || ''
  )
  const [user, setUser] = useState(null)

  const [cart, setCart] = useState({ items: [], total_amount: 0 })
  const [cartCount, setCartCount] = useState(0)
  const [cartOpen, setCartOpen] = useState(false)
  const [cartLoading, setCartLoading] = useState(false)
  const [updatingCartItem, setUpdatingCartItem] = useState(null)
  const [checkoutLoading, setCheckoutLoading] = useState(false)
  const [orderPreview, setOrderPreview] = useState(null)
  const [budgetConfirmed, setBudgetConfirmed] = useState(false)
  const [placedOrder, setPlacedOrder] = useState(null)
  const [trackingInfo, setTrackingInfo] = useState(null)
  const [trackingLoading, setTrackingLoading] = useState(false)
  const [trackingError, setTrackingError] = useState('')

  const [authOpen, setAuthOpen] = useState(false)
  const [authMode, setAuthMode] = useState('login')
  const [authLoading, setAuthLoading] = useState(false)
  const [authError, setAuthError] = useState('')
  const [authMessage, setAuthMessage] = useState('')

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [diet, setDiet] = useState('veg')
  const [allergens, setAllergens] = useState('')
  const [address, setAddress] = useState('')
  const [budget, setBudget] = useState('500')

  const [selectedRestaurant, setSelectedRestaurant] = useState(null)
  const [menu, setMenu] = useState([])
  const [menuLoading, setMenuLoading] = useState(false)
  const [menuError, setMenuError] = useState('')
  const [addingDish, setAddingDish] = useState('')

  const [assistantOpen, setAssistantOpen] = useState(false)
  const [notice, setNotice] = useState('')

  const [chatId] = useState(() => crypto.randomUUID())
  const [chatMessages, setChatMessages] = useState([
    {
      role: 'assistant',
      text: "Hi! I'm Twiggy Genie 🧞. I can help you discover restaurants, explore menus, add food to your cart, and place orders. What would you like today?"
    }
  ])
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [chatError, setChatError] = useState('')


  // Load restaurants whenever the selected city changes.
  useEffect(() => {
    async function loadRestaurants() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${API}/restaurants?city=${encodeURIComponent(city)}`
        )

        if (!response.ok) {
          throw new Error('Unable to load restaurants')
        }

        const data = await response.json()
        const list = Array.isArray(data)
          ? data
          : data.restaurants || data.items || []

        setRestaurants(list)
      } catch {
        setError(
          'Could not connect to the food service. Please start the backend.'
        )
        setRestaurants([])
      } finally {
        setLoading(false)
      }
    }

    loadRestaurants()
  }, [city])

  // Load the logged-in user and cart when a token is available.
  useEffect(() => {
    if (!token) {
      setUser(null)
      setCart({ items: [], total_amount: 0 })
      setCartCount(0)
      return
    }

    async function loadAccount() {
      try {
        const headers = {
          Authorization: `Bearer ${token}`,
        }

        const [userResponse, cartResponse] = await Promise.all([
          fetch(`${API}/me`, { headers }),
          fetch(`${API}/cart`, { headers }),
        ])

        if (userResponse.status === 401 || cartResponse.status === 401) {
          throw new Error('Your session has expired. Please log in again.')
        }

        if (!userResponse.ok) {
          throw new Error(await getError(userResponse))
        }

        if (!cartResponse.ok) {
          throw new Error(await getError(cartResponse))
        }

        const userData = await userResponse.json()
        const cartData = await cartResponse.json()

        setUser(userData)
        setCart(cartData)

        const count = (cartData.items || []).reduce(
          (total, item) => total + item.quantity,
          0
        )
        setCartCount(count)
      } catch (err) {
        localStorage.removeItem('twiggy_token')
        setToken('')
        setUser(null)
        setAuthMessage(err.message)
        setAuthMode('login')
        setAuthOpen(true)
      }
    }

    loadAccount()
  }, [token])

  const filteredRestaurants = useMemo(() => {
    return restaurants.filter((restaurant) => {
      const name = restaurant.name || ''
      const cuisine = restaurant.cuisine || ''

      const matchesSearch =
        name.toLowerCase().includes(search.toLowerCase()) ||
        cuisine.toLowerCase().includes(search.toLowerCase())

      const matchesCategory =
        category === 'All' ||
        cuisine.toLowerCase().includes(category.toLowerCase())

      return matchesSearch && matchesCategory
    })
  }, [restaurants, search, category])

  async function openRestaurant(restaurant) {
    setSelectedRestaurant(restaurant)
    setMenu([])
    setMenuError('')
    setMenuLoading(true)

    try {
      const response = await fetch(
        `${API}/restaurants/${encodeURIComponent(restaurant.id)}/menu`
      )

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      const data = await response.json()
      setMenu(data.menu || [])
    } catch (err) {
      setMenuError(err.message || 'Could not load this restaurant menu.')
    } finally {
      setMenuLoading(false)
    }
  }

  function closeMenu() {
    setSelectedRestaurant(null)
    setMenu([])
    setMenuError('')
  }

  function openLogin() {
    setAuthMode('login')
    setAuthError('')
    setAuthMessage('')
    setAuthOpen(true)
  }

  async function sendChatMessage(event) {
    event?.preventDefault()

    const message = chatInput.trim()

    if (!message || chatLoading) return

    if (!token) {
      setChatError('Please log in to chat with Twiggy Genie.')
      openLogin()
      return
    }

    setChatInput('')
    setChatError('')
    setChatLoading(true)

    try {
      const response = await fetch(`${API}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          chat_id: chatId,
          message
        })
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      const data = await response.json()

      if (!data.success) {
        throw new Error(data.message || 'Genie could not process your message.')
      }

      setChatMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          text: data.reply || 'I could not generate a response.',
          orderPreview: data.order_preview || null,
          orderResult: data.order_result || null
        }
      ])
    } catch (err) {
      setChatError(err.message || 'Unable to connect to Twiggy Genie.')
    } finally {
      setChatLoading(false)
    }
  }



  function logout() {
    localStorage.removeItem('twiggy_token')
    setToken('')
    setUser(null)
    setCart({ items: [], total_amount: 0 })
    setCartCount(0)
    setCartOpen(false)
    setNotice('You have logged out successfully.')
  }

  // Login: backend expects form-urlencoded data, not JSON.
  async function handleLogin(event) {
    event.preventDefault()
    setAuthLoading(true)
    setAuthError('')
    setAuthMessage('')

    try {
      const formData = new URLSearchParams()
      formData.append('username', email)
      formData.append('password', password)

      const response = await fetch(`${API}/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: formData,
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      const data = await response.json()

      localStorage.setItem('twiggy_token', data.access_token)
      setToken(data.access_token)
      setPassword('')
      setAuthOpen(false)
      setNotice('Login successful! Welcome to Twiggy Genie.')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthLoading(false)
    }
  }

  // Signup: send the exact fields required by SignupRequest.
  async function handleSignup(event) {
    event.preventDefault()
    setAuthLoading(true)
    setAuthError('')
    setAuthMessage('')

    try {
      const signupData = {
        email,
        password,
        city,
        diet,
        allergens: allergens
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean),
        address: address.trim() || null,
        budget: Number(budget),
      }

      const response = await fetch(`${API}/signup`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(signupData),
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      setAuthMessage('Account created! Logging you in...')

      // Automatically log in after successful signup.
      const formData = new URLSearchParams()
      formData.append('username', email)
      formData.append('password', password)

      const loginResponse = await fetch(`${API}/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: formData,
      })

      if (!loginResponse.ok) {
        throw new Error(
          'Account created successfully. Please log in using your new account.'
        )
      }

      const loginData = await loginResponse.json()

      localStorage.setItem('twiggy_token', loginData.access_token)
      setToken(loginData.access_token)
      setPassword('')
      setAuthOpen(false)
      setNotice('Welcome to Twiggy Genie! Your account is ready.')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthLoading(false)
    }
  }

  // Refresh the real cart from FastAPI.
  async function refreshCart() {
    if (!token) return

    const response = await fetch(`${API}/cart`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })

    if (!response.ok) {
      throw new Error(await getError(response))
    }

    const data = await response.json()
    setCart(data)

    const count = (data.items || []).reduce(
      (total, item) => total + item.quantity,
      0
    )
    setCartCount(count)
  }

  // Add a dish to the authenticated user's cart.
  async function addToCart(dish) {
    if (!token) {
      setAuthMode('login')
      setAuthError('Please log in before adding food to your cart.')
      setAuthOpen(true)
      return
    }

    setAddingDish(dish.id)
    setNotice('')

    try {
      const response = await fetch(`${API}/cart/add`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1,
        }),
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      await refreshCart()
      setNotice(`${dish.name} added to your cart!`)
    } catch (err) {
      setNotice(err.message)
    } finally {
      setAddingDish('')
    }
  }
  
  // Update cart item quantity.
  async function updateCartQuantity(item, quantity) {
    if (!token) return

    if (quantity < 1 || quantity > 20) return

    setUpdatingCartItem(item.item_id)
    setNotice('')
    setOrderPreview(null)

    try {
      const response = await fetch(
        `${API}/cart/update/${item.item_id}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({ quantity }),
        }
      )

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      await refreshCart()
      setNotice('Cart quantity updated!')
    } catch (err) {
      setNotice(err.message)
    } finally {
      setUpdatingCartItem(null)
    }
  }

  // Remove an item from the cart.
  async function removeCartItem(item) {
    if (!token) return

    setUpdatingCartItem(item.item_id)
    setNotice('')
    setOrderPreview(null)

    try {
      const response = await fetch(
        `${API}/cart/remove/${item.item_id}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      await refreshCart()
      setNotice(`${item.dish_name} removed from cart.`)
    } catch (err) {
      setNotice(err.message)
    } finally {
      setUpdatingCartItem(null)
    }
  }

  // Generate a secure order preview.
  async function previewCheckout() {
    if (!token) {
      setAuthMode('login')
      setAuthError('Please log in before checkout.')
      setAuthOpen(true)
      return
    }

    if (!cart.items?.length) {
      setNotice('Your cart is empty.')
      return
    }

    setCheckoutLoading(true)
    setNotice('')
    setPlacedOrder(null)
    setBudgetConfirmed(false)

    try {
      const response = await fetch(`${API}/orders/preview`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      const data = await response.json()
      setOrderPreview(data)
    } catch (err) {
      setNotice(err.message)
    } finally {
      setCheckoutLoading(false)
    }
  }

  // Place order only after explicit user confirmation.
  async function confirmAndPlaceOrder() {
    if (!orderPreview?.confirmation_id) {
      setNotice('Please preview your order again.')
      return
    }

    if (
      orderPreview.requires_budget_confirmation &&
      !budgetConfirmed
    ) {
      setNotice('Please confirm your order budget first.')
      return
    }

    setCheckoutLoading(true)
    setNotice('')

    try {
      const response = await fetch(`${API}/orders/place`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          confirmation_id: orderPreview.confirmation_id,
          budget_confirmed: budgetConfirmed,
        }),
      })

      if (!response.ok) {
        throw new Error(await getError(response))
      }

      const data = await response.json()

      setPlacedOrder(data)
      setOrderPreview(null)
      setBudgetConfirmed(false)

      await refreshCart().catch(() => {})
    } catch (err) {
      setNotice(err.message)
    } finally {
      setCheckoutLoading(false)
    }
  }
  
  async function trackPlacedOrder() {
  if (!placedOrder?.order_id || !token) {
    setTrackingError('Please log in to track your order.')
    return
  }

  setTrackingLoading(true)
  setTrackingError('')
  setTrackingInfo(null)

  try {
    const response = await fetch(
      `${API}/orders/${placedOrder.order_id}/track`,
      {
        method: 'GET',
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    )

    if (!response.ok) {
      throw new Error(await getError(response))
    }

    const data = await response.json()
    setTrackingInfo(data)
  } catch (err) {
    setTrackingError(err.message)
  } finally {
    setTrackingLoading(false)
  }
}


  function closeAuth() {
    setAuthOpen(false)
    setAuthError('')
    setAuthMessage('')
  }

  return (
    <div className="app">
      <header className="navbar">
        <a className="brand" href="/">
          <span className="brand-icon">🪄</span>
          <span>
            Twiggy<span className="brand-highlight">Genie</span>
          </span>
        </a>

        <div className="location">
          <span>📍</span>
          <div>
            <small>Delivering to</small>
            <select
              value={city}
              onChange={(event) => {
                setCity(event.target.value)
                closeMenu()
              }}
              aria-label="Select city"
            >
              <option>Chennai</option>
              <option>Bengaluru</option>
              <option>Mumbai</option>
              <option>Delhi</option>
              <option>Hyderabad</option>
              <option>Pune</option>
            </select>
          </div>
        </div>

        <nav className="nav-links">
          <a href="#restaurants">Explore food</a>

          <button
            className="cart-button"
            onClick={() => {
              if (!token) {
                openLogin()
              } else {
                setCartOpen(true)
                refreshCart().catch((err) => setNotice(err.message))
              }
            }}
          >
            🛒 Cart <span>{cartCount}</span>
          </button>

          {user ? (
            <button className="login-button" onClick={logout}>
              Logout
            </button>
          ) : (
            <button className="login-button" onClick={openLogin}>
              Login / Sign up
            </button>
          )}
        </nav>
      </header>

      <main>
        <section className="hero-section">
          <div className="hero-content">
            <span className="eyebrow">
              ✨ YOUR PERSONAL FOOD COMPANION
            </span>

            <h1>
              Cravings?
              <br />
              <span>We've got</span> the magic.
            </h1>

            <p>
              Discover amazing food around you. Let our AI assistant
              find the perfect meal for your mood, taste and budget.
            </p>

            <div className="hero-actions">
              <a href="#restaurants" className="primary-button">
                Explore restaurants <span>→</span>
              </a>

              <button
                className="secondary-button"
                onClick={() => setAssistantOpen(true)}
              >
                ✨ Ask Genie
              </button>
            </div>

            <div className="hero-stats">
              <div><strong>120+</strong><small>Restaurants</small></div>
              <div><strong>3,000+</strong><small>Dishes</small></div>
              <div><strong>AI</strong><small>Food assistant</small></div>
            </div>
          </div>

          <div className="hero-art">
            <div className="hero-circle"></div>
            <div className="hero-food">🍱</div>
            <span className="floating-card floating-one">
              🍕 Pizza time!
            </span>
            <span className="floating-card floating-two">😋</span>

            <input
              type="search"
              placeholder="Search restaurants or cuisines..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </section>

        <section className="category-section">
          <div className="section-heading">
            <h2>Explore categories</h2>
            <span>Something tasty for everyone</span>
          </div>

          <div className="category-list">
            {categories.map((item) => (
              <button
                key={item.name}
                className={`category-item ${
                  category === item.name ? 'active' : ''
                }`}
                onClick={() => setCategory(item.name)}
              >
                <span>{item.emoji}</span>
                {item.name}
              </button>
            ))}
          </div>
        </section>

        <section className="restaurants-section" id="restaurants">
          <div className="section-heading">
            <div>
              <span className="section-kicker">HANDPICKED FOR YOU</span>
              <h2>Popular restaurants</h2>
            </div>
            <span className="city-label">📍 {city}</span>
          </div>

          {loading && (
            <p className="status-message">Finding delicious places...</p>
          )}

          {!loading && error && (
            <p className="status-message error-message">{error}</p>
          )}

          {!loading && !error && filteredRestaurants.length === 0 && (
            <p className="status-message">
              No matching restaurants found. Try another search or category.
            </p>
          )}

          <div className="restaurant-grid">
            {filteredRestaurants.map((restaurant, index) => (
              <article
                className="restaurant-card"
                key={restaurant.id || index}
                onClick={() => openRestaurant(restaurant)}
                role="button"
                tabIndex={0}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') openRestaurant(restaurant)
                }}
              >
                <div className={`restaurant-image image-${index % 4}`}>
                  <span>{['🥗', '🍕', '🍲', '🥗'][index % 4]}</span>
                  <span className="rating">
                    ⭐ {restaurant.rating || 'New'}
                  </span>
                </div>

                <div className="restaurant-card-content">
                  <h3>{restaurant.name}</h3>
                  <p>{restaurant.cuisine || 'Multi-cuisine'}</p>

                  <div className="restaurant-meta">
                    <span>📍 {restaurant.city || city}</span>
                    <span>
                      ₹ {restaurant.price_band || 'Budget friendly'}
                    </span>
                  </div>

                  <p className="restaurant-open">
                    {restaurant.is_open ? '🟢 Open' : '🔴 Closed'}
                  </p>

                  <button
                    className="primary-button"
                    onClick={(event) => {
                      event.stopPropagation()
                      openRestaurant(restaurant)
                    }}
                  >
                    View menu →
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="genie-banner">
          <div className="genie-emoji">🧞</div>
          <div>
            <span className="section-kicker">MEET YOUR FOOD GENIE</span>
            <h2>Not sure what to eat?</h2>
            <p>
              Tell Genie your cravings, dietary preferences and budget.
            </p>
          </div>
          <button onClick={() => setAssistantOpen(true)}>
            Chat with Genie →
          </button>
        </section>
      </main>

      <footer>
        <a className="brand footer-brand" href="/">
          🪄 Twiggy<span className="brand-highlight">Genie</span>
        </a>
        <p>Made with ❤️ for food lovers.</p>
        <span>© 2026 Twiggy Genie</span>
      </footer>

      {/* RESTAURANT MENU */}
      {selectedRestaurant && (
        <div className="assistant-overlay" onClick={closeMenu}>
          <section
            className="assistant-panel menu-panel"
            onClick={(event) => event.stopPropagation()}
          >
            <button className="close-button" onClick={closeMenu}>
              ✕
            </button>

            <span className="section-kicker">RESTAURANT MENU</span>
            <h2>{selectedRestaurant.name}</h2>
            <p>
              {selectedRestaurant.cuisine || 'Multi-cuisine'} ·{' '}
              {selectedRestaurant.city}
            </p>

            {menuLoading && (
              <p className="status-message">Loading menu...</p>
            )}

            {menuError && (
              <p className="status-message error-message">{menuError}</p>
            )}

            {!menuLoading && !menuError && menu.length === 0 && (
              <p className="status-message">
                No dishes available in this menu.
              </p>
            )}

            <div className="menu-list">
              {menu.map((dish) => (
                <div className="menu-item" key={dish.id}>
                  <div>
                    <h3>{dish.name}</h3>
                    <p>
                      {dish.veg_type || 'Not specified'}
                      {dish.jain_friendly ? ' · Jain friendly' : ''}
                    </p>
                    <small>
                      {dish.prep_minutes
                        ? `${dish.prep_minutes} min · `
                        : ''}
                      ⭐ {dish.rating || 'New'}
                    </small>
                    <h3>₹{dish.price}</h3>
                  </div>

                  <button
                    className="primary-button"
                    disabled={addingDish === dish.id}
                    onClick={() => addToCart(dish)}
                  >
                    {addingDish === dish.id ? 'Adding...' : 'Add +'}
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* LOGIN AND SIGNUP */}
      {authOpen && (
        <div className="assistant-overlay" onClick={closeAuth}>
          <section
            className="assistant-panel"
            onClick={(event) => event.stopPropagation()}
            style={{ maxHeight: '90vh', overflowY: 'auto' }}
          >
            <button className="close-button" onClick={closeAuth}>
              ✕
            </button>

            <span className="section-kicker">WELCOME TO TWIGGY GENIE</span>
            <h2>
              {authMode === 'login' ? 'Login to your account' : 'Create your account'}
            </h2>

            <div style={{ display: 'flex', gap: '10px', margin: '16px 0' }}>
              <button
                className="secondary-button"
                onClick={() => {
                  setAuthMode('login')
                  setAuthError('')
                  setAuthMessage('')
                }}
              >
                Login
              </button>
              <button
                className="secondary-button"
                onClick={() => {
                  setAuthMode('signup')
                  setAuthError('')
                  setAuthMessage('')
                }}
              >
                Sign up
              </button>
            </div>

            <form
              onSubmit={
                authMode === 'login' ? handleLogin : handleSignup
              }
              style={{ display: 'grid', gap: '12px' }}
            >
              <input
                type="email"
                placeholder="Email address"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <input
                type="password"
                placeholder="Password (minimum 8 characters)"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                minLength={8}
                required
              />

              {authMode === 'signup' && (
                <>
                  <label>
                    Delivery city
                    <select
                      value={city}
                      onChange={(event) => setCity(event.target.value)}
                    >
                      <option>Chennai</option>
                      <option>Bengaluru</option>
                      <option>Mumbai</option>
                      <option>Delhi</option>
                      <option>Hyderabad</option>
                      <option>Pune</option>
                    </select>
                  </label>

                  <label>
                    Food preference
                    <select
                      value={diet}
                      onChange={(event) => setDiet(event.target.value)}
                    >
                      <option value="veg">Vegetarian</option>
                      <option value="nonveg">Non-vegetarian</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                    </select>
                  </label>

                  <input
                    type="text"
                    placeholder="Allergens (comma separated, optional)"
                    value={allergens}
                    onChange={(event) => setAllergens(event.target.value)}
                  />

                  <input
                    type="text"
                    placeholder="Delivery address (optional)"
                    value={address}
                    onChange={(event) => setAddress(event.target.value)}
                  />

                  <input
                    type="number"
                    placeholder="Food budget in ₹"
                    min="1"
                    value={budget}
                    onChange={(event) => setBudget(event.target.value)}
                    required
                  />
                </>
              )}

              {authError && (
                <p className="status-message error-message">
                  {authError}
                </p>
              )}

              {authMessage && (
                <p className="status-message">{authMessage}</p>
              )}

              <button
                className="primary-button"
                type="submit"
                disabled={authLoading}
              >
                {authLoading
                  ? 'Please wait...'
                  : authMode === 'login'
                    ? 'Login'
                    : 'Create account'}
              </button>
            </form>
          </section>
        </div>
      )}

      
      {/* CART */}
      {cartOpen && (
        <div
          className="assistant-overlay"
          onClick={() => setCartOpen(false)}
        >
          <section
            className="assistant-panel menu-panel"
            onClick={(event) => event.stopPropagation()}
            style={{ maxHeight: '90vh', overflowY: 'auto' }}
          >
            <button
              className="close-button"
              onClick={() => setCartOpen(false)}
            >
              ×
            </button>

            <span className="section-kicker">YOUR ORDER</span>
            <h2>Shopping cart</h2>

            {placedOrder && (
              <div className="status-message">
                <h3>Order placed successfully!</h3>
                <p>Order ID: #{placedOrder.order_id}</p>
                <p>Status: {placedOrder.status}</p>
                <p>
                  Total: ₹{Number(placedOrder.total_amount).toFixed(2)}
                </p>
                <button
                  className="primary-button"
                  onClick={trackPlacedOrder}
                  disabled={trackingLoading}
                >
                  {trackingLoading ? 'Checking order...' : 'Track Order'}
                </button>
                  {trackingError && (
  <p className="error-message">{trackingError}</p>
)}

{trackingInfo && (
  <div className="status-message">
    <h3>Order Tracking</h3>
    <p>Order ID: #{trackingInfo.order_id}</p>
    <p>Status: {trackingInfo.status}</p>
    <p>
      Total: ₹{Number(trackingInfo.total_amount).toFixed(2)}
    </p>
  </div>
)}
                <button
                  className="secondary-button"
                  onClick={() => setPlacedOrder(null)}
                >
                  Continue shopping
                </button>
              </div>
            )}

            {cart.items?.length === 0 && !placedOrder ? (
              <p className="status-message">
                Your cart is empty. Explore restaurants and add some food!
              </p>
            ) : cart.items?.length > 0 ? (
              <>
                <div className="menu-list">
                  {cart.items.map((item) => (
                    <div className="menu-item" key={item.item_id}>
                      <div style={{ flex: 1 }}>
                        <h3>{item.dish_name}</h3>
                        <p>
                          ₹{Number(item.price).toFixed(2)} each
                        </p>

                        <div
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            marginTop: '10px',
                          }}
                        >
                          <button
                            className="secondary-button"
                            disabled={
                              updatingCartItem === item.item_id ||
                              item.quantity <= 1
                            }
                            onClick={() =>
                              updateCartQuantity(item, item.quantity - 1)
                            }
                          >
                            −
                          </button>

                          <strong>{item.quantity}</strong>

                          <button
                            className="secondary-button"
                            disabled={
                              updatingCartItem === item.item_id ||
                              item.quantity >= 20
                            }
                            onClick={() =>
                              updateCartQuantity(item, item.quantity + 1)
                            }
                          >
                            +
                          </button>

                          <button
                            className="secondary-button"
                            disabled={updatingCartItem === item.item_id}
                            onClick={() => removeCartItem(item)}
                          >
                            Remove
                          </button>
                        </div>
                      </div>

                      <strong>
                        ₹{Number(item.item_total).toFixed(2)}
                      </strong>
                    </div>
                  ))}
                </div>

                <div style={{ marginTop: '20px' }}>
                  <h2>
                    Total: ₹{Number(cart.total_amount || 0).toFixed(2)}
                  </h2>

                  <p className="status-message">
                    Review your cart before proceeding to checkout.
                  </p>

                  <button
                    className="primary-button"
                    disabled={checkoutLoading || updatingCartItem !== null}
                    onClick={previewCheckout}
                    style={{ width: '100%', marginTop: '12px' }}
                  >
                    {checkoutLoading
                      ? 'Please wait...'
                      : 'Preview order'}
                  </button>
                </div>
              </>
            ) : null}

            {orderPreview && (
              <div style={{ marginTop: '24px' }}>
                <div className="section-kicker">ORDER REVIEW</div>
                <h2>Confirm your order</h2>

                {orderPreview.items.map((item) => (
                  <div
                    className="menu-item"
                    key={item.dish_id}
                  >
                    <div>
                      <h3>{item.dish_name}</h3>
                      <p>Quantity: {item.quantity}</p>
                    </div>
                    <strong>
                      ₹{Number(item.item_total).toFixed(2)}
                    </strong>
                  </div>
                ))}

                <h2 style={{ marginTop: '16px' }}>
                  Total: ₹
                  {Number(orderPreview.total_amount).toFixed(2)}
                </h2>

                <p className="status-message">
                  Confirmation ID: {orderPreview.confirmation_id}
                </p>

                {orderPreview.requires_budget_confirmation && (
                  <label
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '10px',
                      margin: '16px 0',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={budgetConfirmed}
                      onChange={(event) =>
                        setBudgetConfirmed(event.target.checked)
                      }
                    />
                    I confirm this order exceeds my ₹2,000 budget threshold.
                  </label>
                )}

                <p className="status-message">
                  By clicking Place order, you explicitly confirm this purchase.
                </p>

                <button
                  className="primary-button"
                  disabled={
                    checkoutLoading ||
                    (orderPreview.requires_budget_confirmation &&
                      !budgetConfirmed)
                  }
                  onClick={confirmAndPlaceOrder}
                  style={{ width: '100%' }}
                >
                  {checkoutLoading ? 'Placing order...' : 'Place order'}
                </button>

                <button
                  className="secondary-button"
                  disabled={checkoutLoading}
                  onClick={() => {
                    setOrderPreview(null)
                    setBudgetConfirmed(false)
                  }}
                  style={{ width: '100%', marginTop: '10px' }}
                >
                  Cancel preview
                </button>
              </div>
            )}
          </section>
        </div>
      )}


      
      {/* TWIGGY GENIE AI CHAT */}
      {assistantOpen && (
        <div
          className="assistant-overlay"
          onClick={() => setAssistantOpen(false)}
        >
          <section
            className="assistant-panel"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="assistant-header">
              <div className="assistant-icon">🧞</div>

              <div>
                <h2>Twiggy Genie</h2>
                <p>Your personal AI food assistant</p>
              </div>

              <button
                className="close-button"
                onClick={() => setAssistantOpen(false)}
                aria-label="Close chat"
              >
                ✕
              </button>
            </div>

            <div className="chat-messages">
              {chatMessages.map((message, index) => (
                <div
                  key={index}
                  className={`chat-message ${message.role}`}
                >
                  <div className="chat-message-text">{message.text}</div>

                  {message.orderPreview && (
                    <div className="order-preview-card">
                      <h3>Order Preview</h3>

                      {Array.isArray(message.orderPreview.items) &&
                      message.orderPreview.items.length > 0 ? (
                        message.orderPreview.items.map((item, itemIndex) => (
                          <div
                            className="order-preview-item"
                            key={`${item.dish || 'dish'}-${itemIndex}`}
                          >
                            <div className="order-preview-details">
                              <strong className="order-preview-dish">
                                {item.dish || 'Food item'}
                              </strong>

                              {item.restaurant && (
                                <span className="order-preview-restaurant">
                                  {item.restaurant}
                                </span>
                              )}

                              <span className="order-preview-unit-price">
                                ₹{Number(item.unit_price || 0).toFixed(2)}
                                {' × '}
                                {Number(item.quantity || 0)}
                              </span>
                            </div>

                            <strong className="order-preview-subtotal">
                              ₹{Number(item.subtotal || 0).toFixed(2)}
                            </strong>
                          </div>
                        ))
                      ) : (
                        <p className="order-preview-empty">
                          No item details were returned for this preview.
                        </p>
                      )}

                      <div className="order-preview-total">
                        <strong>Total Amount</strong>
                        <strong>
                          ₹{Number(
                            message.orderPreview.total_amount || 0
                          ).toFixed(2)}
                        </strong>
                      </div>

                      {message.orderPreview.requires_budget_confirmation && (
                        <p className="order-preview-warning">
                          This order exceeds the ₹2,000 budget threshold.
                          Confirm the budget before proceeding.
                        </p>
                      )}

                      {message.orderPreview.expires_at && (
                        <small className="order-preview-expiry">
                          Preview expires:{' '}
                          {new Date(
                            message.orderPreview.expires_at
                          ).toLocaleString()}
                        </small>
                      )}
                    </div>
                  )}
                </div>
              ))}

              {chatLoading && (
                <div className="chat-message assistant">
                  Genie is thinking...
                </div>
              )}
            </div>

            {chatError && (
              <div className="chat-status" role="alert">
                {chatError}
              </div>
            )}

            <form
              className="chat-input-area"
              onSubmit={sendChatMessage}
            >
              <textarea
                value={chatInput}
                onChange={(event) => setChatInput(event.target.value)}
                placeholder="Ask Genie about food..."
                rows={1}
                disabled={chatLoading}
              />

              <button
                type="submit"
                className="chat-send-button"
                disabled={chatLoading || !chatInput.trim()}
              >
                {chatLoading ? '...' : 'Send'}
              </button>
            </form>
          </section>
        </div>
      )}

      {notice && (
        <div
          role="status"
          onClick={() => setNotice('')}
          style={{
            position: 'fixed',
            bottom: '20px',
            right: '20px',
            zIndex: 2000,
            background: '#29251f',
            color: 'white',
            padding: '14px 20px',
            borderRadius: '10px',
            maxWidth: '340px',
            cursor: 'pointer',
          }}
        >
          {notice} ✕
        </div>
      )}
    </div>
  )
}

export default App
